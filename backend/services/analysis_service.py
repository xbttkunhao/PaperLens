"""分析任务服务：任务状态机、后台分析编排、进度追踪、结果缓存。

设计原则：
- 内存状态存储（MVP 简单方案，后续可升级 SQLite）
- paper_id 即 task_id（每个论文一个分析任务，一对一映射）
- analyze_paper 通过 asyncio.create_task 后台执行（IO-bound，不阻塞请求）
- 进度回调更新内存中的任务状态
- 分析结果额外序列化到 data/outputs/{paper_id}/result.json（调试 / 持久化）

状态机：
    pending（已上传未分析）→ analyzing → complete
                                        ↘ failed
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from typing import Any

from backend.core.config import get_settings
from backend.core.exceptions import AnalysisError, PaperNotFoundError
from backend.models.response import StatusResponse, TaskResponse
from engine.pdf_parser.extractor import ParsedDocument

logger = logging.getLogger(__name__)


@dataclass
class _TaskState:
    """单个分析任务的运行时状态。"""

    paper_id: str
    status: str = "analyzing"  # analyzing | complete | failed
    progress: float = 0.0
    message: str = "开始分析..."
    result: Any | None = None  # engine.llm.AnalysisResult
    error: str | None = None
    task: asyncio.Task | None = None  # 后台 asyncio Task 引用


class AnalysisService:
    """分析任务生命周期管理（进程内单例）。"""

    def __init__(self) -> None:
        self._parsed: dict[str, ParsedDocument] = {}
        self._tasks: dict[str, _TaskState] = {}
        # 并发控制信号量（懒创建，绑定当前事件循环；跨循环时重建）
        self._semaphore: asyncio.Semaphore | None = None
        self._sem_loop: object | None = None

    # ---- concurrency gate ----
    def _get_semaphore(self) -> asyncio.Semaphore:
        """获取绑定当前事件循环的并发信号量（跨循环自动重建）。"""
        from backend.core.config import get_settings

        loop = asyncio.get_running_loop()
        if self._semaphore is None or self._sem_loop is not loop:
            self._semaphore = asyncio.Semaphore(get_settings().max_parallel_analyses)
            self._sem_loop = loop
        return self._semaphore

    # ---- parsed document cache ----
    def cache_parsed(self, paper_id: str, parsed: ParsedDocument) -> None:
        """上传后缓存解析文档，供后续分析使用。"""
        self._parsed[paper_id] = parsed

    def get_parsed(self, paper_id: str) -> ParsedDocument:
        """获取缓存的解析文档；不存在时抛 PaperNotFoundError(404)。"""
        parsed = self._parsed.get(paper_id)
        if parsed is None:
            raise PaperNotFoundError(f"论文不存在：{paper_id}")
        return parsed

    # ---- analysis lifecycle ----
    async def start_analysis(self, paper_id: str, provider: Any, options: dict) -> TaskResponse:
        """启动后台分析任务。

        若该论文正在分析中则抛 AnalysisError(409)；重复启动会取消旧任务后重建。
        """
        parsed = self.get_parsed(paper_id)  # 论文不存在 → 404

        existing = self._tasks.get(paper_id)
        if existing is not None and existing.status == "analyzing":
            raise AnalysisError(
                "该论文正在分析中，请等待完成后再试",
                code="analysis_in_progress",
                status_code=409,
            )
        if existing is not None and existing.task is not None and not existing.task.done():
            existing.task.cancel()

        state = _TaskState(paper_id=paper_id)
        self._tasks[paper_id] = state

        def _on_progress(stage: str, progress: float, message: str) -> None:
            """进度回调：由 analyze_paper 在事件循环中同步调用，更新内存状态。"""
            cur = self._tasks.get(paper_id)
            if cur is not None:
                cur.progress = progress
                cur.message = message

        async def _run_analysis() -> None:
            try:
                from engine.llm import analyze_paper

                logger.info("分析任务开始: paper=%s provider=%s options=%s", paper_id, provider.model_name, options)

                # 空文本检测：无可提取文本（如扫描件）时直接标记失败，避免空 prompt 调 LLM
                full_text = getattr(parsed, "full_text", "") or ""
                if not full_text.strip():
                    state.status = "failed"
                    state.error = "PDF 无可提取文本"
                    state.message = "PDF 无可提取文本（可能是扫描件），请尝试上传 OCR 版本"
                    logger.warning("分析失败(空文本): paper=%s", paper_id)
                    return

                # 并发门控：限制同时进行的分析任务数（config.max_parallel_analyses）
                async with self._get_semaphore():
                    result = await analyze_paper(
                        parsed,
                        provider,
                        options=options,
                        progress_callback=_on_progress,
                    )

                # 容错检查：analyze_paper 任务级容错，单个任务失败不抛异常。
                # 但若所有启用的任务全部失败（如 API Key 无效 / 网络问题），
                # 整体应标记为 failed，而非返回空结果冒充完成。
                enabled = [k for k, v in options.items() if v]
                raw = getattr(result, "raw_responses", {})
                errored = [k for k in enabled if f"{k}_error" in raw]
                if enabled and len(errored) == len(enabled):
                    first_err = raw.get(f"{errored[0]}_error", "未知错误")
                    state.status = "failed"
                    state.error = f"全部分析任务失败：{first_err}"
                    state.message = f"分析失败：{first_err}"
                    logger.error("分析失败(全任务): paper=%s err=%s", paper_id, first_err)
                    return

                state.status = "complete"
                state.progress = 1.0
                state.message = "分析完成"
                state.result = result
                self._save_result_to_disk(paper_id, result)
                logger.info("分析完成: paper=%s", paper_id)
            except asyncio.CancelledError:
                state.status = "failed"
                state.error = "任务已被取消"
                state.message = "分析已被取消"
            except Exception as exc:  # noqa: BLE001 - 后台任务整体兜底，不向上抛
                state.status = "failed"
                state.error = f"{type(exc).__name__}: {exc}"
                state.message = f"分析失败：{exc}"
                logger.exception("分析任务异常: paper=%s", paper_id)

        state.task = asyncio.create_task(_run_analysis())

        return TaskResponse(task_id=paper_id, paper_id=paper_id, status="analyzing")

    # ---- status & result ----
    def get_status(self, paper_id: str) -> StatusResponse:
        """查询分析状态。论文不存在 → 404；已上传未分析 → pending。"""
        self.get_parsed(paper_id)

        state = self._tasks.get(paper_id)
        if state is None:
            return StatusResponse(paper_id=paper_id, status="pending", progress=0.0, message="尚未开始分析")
        return StatusResponse(paper_id=paper_id, status=state.status, progress=state.progress, message=state.message)

    def get_result(self, paper_id: str) -> Any:
        """获取分析结果（engine 的 AnalysisResult）。

        未开始 → 404；分析中 → 409；失败 → 500；成功 → 返回结果对象。
        """
        self.get_parsed(paper_id)

        state = self._tasks.get(paper_id)
        if state is None:
            raise AnalysisError("尚未开始分析", code="analysis_not_found", status_code=404)
        if state.status == "analyzing":
            raise AnalysisError("分析尚未完成", code="analysis_in_progress", status_code=409)
        if state.status == "failed":
            raise AnalysisError(state.error or "分析失败", code="analysis_failed", status_code=500)
        if state.result is None:
            raise AnalysisError("分析结果为空", code="result_empty", status_code=500)
        return state.result

    # ---- cleanup ----
    def delete_task(self, paper_id: str) -> None:
        """取消后台任务并清理内存状态（幂等）。"""
        state = self._tasks.pop(paper_id, None)
        if state is not None and state.task is not None and not state.task.done():
            state.task.cancel()
        self._parsed.pop(paper_id, None)

    def reset_concurrency(self) -> None:
        """重置并发信号量（测试隔离：切换事件循环时调用）。"""
        self._semaphore = None
        self._sem_loop = None

    # ---- persistence ----
    @staticmethod
    def _save_result_to_disk(paper_id: str, result: Any) -> None:
        """持久化分析结果到 data/outputs/{paper_id}/result.json。"""
        settings = get_settings()
        output_dir = settings.output_dir / paper_id
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "result.json").write_text(
            json.dumps(result.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


# 进程内单例
_analysis_service: AnalysisService | None = None


def get_analysis_service() -> AnalysisService:
    """获取 AnalysisService 单例。"""
    global _analysis_service
    if _analysis_service is None:
        _analysis_service = AnalysisService()
    return _analysis_service
