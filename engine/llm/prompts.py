"""Prompt 模板库。

六类分析输出的 Prompt 模板。
使用 {placeholder} 格式填充论文文本。

每个 Prompt 遵循：
SYSTEM: 专业学术审稿人角色设定
USER: [论文文本] + JSON 输出格式要求
"""

# ---- 通用系统提示词 ----
SYSTEM_REVIEWER = "你是专业的学术论文审稿人，擅长快速、准确地提炼论文要点并提出批判性问题。"

# ---- 论文摘要 ----
SUMMARY_PROMPT = """
请阅读以下论文，并生成一段 200-300 字的中文摘要，涵盖：
1. 论文研究的问题
2. 提出的方法
3. 主要结果与结论

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"summary": "摘要文本"}}
"""

# ---- 核心贡献 ----
CONTRIBUTIONS_PROMPT = """
请阅读以下论文，提取 3-5 条核心贡献，每条用一句话概括。

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"contributions": ["贡献1", "贡献2", "..."]}}
"""

# ---- 方法流程图 ----
METHOD_PROMPT = """
请阅读以下论文的方法部分，生成一个 Mermaid 流程图，
展示论文方法的处理流程（从输入到输出的各个步骤）。

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"flowchart": "graph TD; A[步骤1] --> B[步骤2]"}}
"""

# ---- 关键公式解释 ----
FORMULA_PROMPT = """
请阅读以下论文，识别其中 3-5 个关键公式，并对每个公式：
1. 用通俗语言解释其含义
2. 解释每个变量的含义
3. 说明该公式在论文中的作用

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"formulas": [{{"latex": "公式LaTeX", "explanation": "解释", "variables": {{"变量": "含义"}}}}]}}
"""

# ---- 实验结果总结 ----
EXPERIMENTS_PROMPT = """
请阅读以下论文的实验部分，总结：
1. 实验设置（数据集、评估指标、baseline）
2. 主要实验结果的对比
3. 结论与讨论

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"setup": "...", "results": "...", "conclusion": "..."}}
"""

# ---- Reviewer 问题 ----
REVIEWER_PROMPT = """
请阅读以下论文，从方法论、评估、假设、可复现性等角度，
提出 5-8 个批判性审稿问题。

论文内容：
{paper_text}

请按以下 JSON 格式输出：
{{"questions": ["问题1", "问题2", "..."]}}
"""
