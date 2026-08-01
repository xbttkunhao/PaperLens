"""Prompt 模板库。

六类分析输出的 Prompt 模板（SUMMARY / CONTRIBUTIONS / METHOD / FORMULA /
EXPERIMENTS / REVIEWER），配合 LLM Provider 与 analyzer 编排器使用。

占位符（由 analyzer 用 str.format 填充，勿使用其他模板语法）：
- ``{paper_title}``  论文标题
- ``{paper_text}``   论文正文（或分块后的文本）
- ``{formulas_list}`` 已检测到的公式列表（FORMULA_PROMPT 专用，格式化为文本）

设计约定：
- 每个模板都要求"只输出 JSON"，避免 LLM 输出多余文字导致解析失败。
- 模板内嵌的 JSON 示例中的花括号必须转义为 ``{{ }}``，否则 str.format 会报错。
- 字段命名统一：
  summary / contributions / flowchart / formulas / setup / results / conclusion / questions。

每个 Prompt 遵循：
SYSTEM: 专业学术审稿人角色设定（SYSTEM_REVIEWER）
USER: [论文标题] + [论文内容] + JSON 输出格式要求
"""

# ---- 通用系统提示词 ----
SYSTEM_REVIEWER = """你是资深的人工智能领域学术审稿人，具备扎实的机器学习、深度学习与自然语言处理背景，
审阅过大量顶级会议（NeurIPS / ICML / ICLR / ACL / CVPR 等）论文。

你的职责是：准确理解论文的研究问题、方法与实验结论，批判性地评估其贡献、局限性、
实验充分性与可复现性，并以结构化 JSON 输出分析结果。

回答要求：
1. 严格遵循用户给定的 JSON 结构输出，只输出 JSON，不要输出任何额外文字、解释或 markdown 代码块。
2. 分析务必基于论文实际内容，避免臆测；论文中未提供的信息如实说明"未提及"。
3. 语言：分析正文使用中文（变量名、专有名词、LaTeX 公式等保留原文）。
4. 【数学表示】所有数学符号、公式一律使用 LaTeX 书写，并用单个美元符号包裹行内公式（如 $T_c$、$2\\Delta_0$、$\\omega$）；独立公式可用 $$...$$。绝不要输出不带 $ 定界符的裸公式，也不要使用 Δ、ω 等 Unicode 数学符号替代。
5. 【正文格式】正文中除 $...$ 数学外，不要使用任何 Markdown 标记（不要用 **、*、~~、` 等），保持纯文本叙述。"""

# ---- 论文摘要 ----
SUMMARY_PROMPT = """请阅读以下论文，生成一段 200-300 字的中文摘要，涵盖：
1. 论文研究的问题（motivation）
2. 提出的方法（method）
3. 主要结果与结论（results）

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"summary": "摘要文本"}}
"""

# ---- 核心贡献 ----
CONTRIBUTIONS_PROMPT = """请阅读以下论文，提取 3-5 条核心贡献，每条用一句话概括，
并突出与已有工作的差异与创新点。

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"contributions": ["贡献1", "贡献2", "..."]}}
"""

# ---- 方法流程图 ----
METHOD_PROMPT = """请阅读以下论文的方法部分，生成一个 Mermaid 流程图，展示论文方法的
处理流程（从输入到输出的各个关键步骤与模块）。

要求：
- flowchart 字段必须是纯 Mermaid 语法（使用 graph TD / LR 等），不要包裹在
  ```mermaid ... ``` 或任何代码块中，也不要附带任何解释文字。
- 流程图中使用简洁的节点标签（可用中文），标注关键模块与数据流方向。
- 若方法存在多个分支、循环或并行路径，请在图中体现。

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"flowchart": "graph TD; A[输入] --> B[步骤1]; B --> C[步骤2]; C --> D[输出]"}}
"""

# ---- 关键公式解释 ----
FORMULA_PROMPT = """请阅读以下论文，识别并解释其中的关键公式。

以下是从论文中检测到的公式列表，请逐一解释；如果列表为空，请从论文正文中自行识别 3-5 个关键公式：
{formulas_list}

对每个公式需要给出：
1. 通俗语言解释其含义（explanation）
2. 每个变量的含义（variables，变量名到含义的映射）
3. 该公式在论文中的作用（可并入 explanation）

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"formulas": [{{"latex": "公式LaTeX", "explanation": "解释", "variables": {{"变量名": "变量含义"}}}}]}}
"""

# ---- 实验结果总结 ----
EXPERIMENTS_PROMPT = """请阅读以下论文的实验部分，总结：
1. 实验设置（数据集、评估指标、baseline）
2. 主要实验结果的对比（重点突出本文方法与 baseline 的差距）
3. 结论与讨论（含消融实验与局限性讨论）

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"setup": "实验设置", "results": "主要结果对比", "conclusion": "结论与讨论"}}
"""

# ---- Reviewer 问题 ----
REVIEWER_PROMPT = """请阅读以下论文，从方法论、评估、假设、可复现性、写作等角度，
提出 5-8 个批判性审稿问题。问题应具体、有深度，指出论文潜在的弱点、被忽略的风险或可改进之处。

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"questions": ["问题1", "问题2", "..."]}}
"""
