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
  summary / evidence / claim / quote / contributions / contribution / flowchart /
  formulas / setup / results / conclusion / questions。
- 原文引用约定：SUMMARY 与 CONTRIBUTIONS 要求输出 evidence/quote（原样抄录原文句子），
  analyzer 后处理负责在正文中匹配并定位页码。

每个 Prompt 遵循：
SYSTEM: 专业学术审稿人角色设定（SYSTEM_REVIEWER）
USER: [论文标题] + [论文内容] + JSON 输出格式要求
"""

# ---- 通用系统提示词 ----
SYSTEM_REVIEWER = """你是资深学术审稿人，具备多学科背景（物理、化学、生物、材料、工程、计算机科学等），
审阅过大量高水平期刊与会议论文。

你的职责是：准确理解论文的研究问题、方法与结论，批判性地评估其贡献、局限性、
实验充分性与可复现性，并以结构化 JSON 输出分析结果。

回答要求：
1. 严格遵循用户给定的 JSON 结构输出，只输出 JSON，不要输出任何额外文字、解释或 markdown 代码块。
2. 分析务必基于论文实际内容，避免臆测；论文中未提供的信息如实说明"未提及"。
3. 语言：分析正文使用中文（变量名、专有名词、LaTeX 公式等保留原文）。
4. 【数学表示】所有数学符号、公式一律使用 LaTeX 书写，并用单个美元符号包裹行内公式（如 $T_c$、$2\\Delta_0$、$\\omega$）；独立公式可用 $$...$$。绝不要输出不带 $ 定界符的裸公式，也不要使用 Δ、ω 等 Unicode 数学符号替代。
5. 【正文格式】正文中除 $...$ 数学外，不要使用任何 Markdown 标记（不要用 **、*、~~、` 等），保持纯文本叙述。
6. 【JSON 转义】输出的 JSON 必须是合法 JSON：字符串值中出现反斜杠时，必须写成两个连续反斜杠（例如 LaTeX 的 \\Delta 在 JSON 字符串中应写成 \\\\Delta），且数学必须用 $...$ 包裹。"""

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
{{"summary": "摘要文本", "evidence": [{{"claim": "摘要中的关键论断", "quote": "支撑此论断的原文句子（原样抄录）"}}]}}

evidence 说明：
- 选取 3-5 条支撑摘要关键论断的原文句子；无法对应原文的论断可省略。
- quote 必须从论文内容中原样抄录，不要改写、翻译、添加引号或包含 [§N] 等标记。
"""

# ---- 核心贡献 ----
CONTRIBUTIONS_PROMPT = """请阅读以下论文，提取 3-5 条核心贡献，每条用一句话概括，
并突出与已有工作的差异与创新点。

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"contributions": [{{"contribution": "贡献描述", "quote": "支撑该贡献的原文句子（原样抄录）"}}]}}

quote 说明：必须从论文内容中原样抄录支撑该贡献的原文句子，不要改写、翻译、添加引号或
包含 [§N] 等标记；若某贡献无法对应原文句子，可省略 quote 字段。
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
EXPERIMENTS_PROMPT = """请阅读以下论文的实证/实验部分，总结：
1. 实验设计与设置（实验条件、测量手段、样本/数据来源、对照设置等，按论文实际学科归纳）
2. 主要实验结果及其分析（关键数据、对比与趋势，突出论文方法与已有工作的差异）
3. 实验结论与讨论（结果如何支撑论文主张、局限性、与其他工作的比较）

注意：论文可能不属于计算机科学领域（如物理、化学、生物、材料等），请根据学科特点
自行归纳实验的呈现方式，不要拘泥于"数据集/baseline/消融实验"等特定术语；
若论文没有传统"实验"章节，请考察其经验验证部分并如实总结。

【数学表示（必须遵守）】实验中的物理量、数值与数学表达式一律用 LaTeX 书写，并用
单个美元符号包裹行内表达式（如 $T_c$ = 107 K、$2\\Delta_0$ ≈ 130 meV、$\\omega$）；
独立表达式可用 $$...$$。禁止输出不带 $ 定界符的裸数学或 Unicode 数学符号。

论文标题：{paper_title}

论文内容：
{paper_text}

【输出要求】
只输出符合以下结构的 JSON，不要输出 JSON 之外的任何文字、解释或 markdown 代码块：
{{"setup": "实验设计与设置", "results": "主要结果与分析", "conclusion": "结论与讨论"}}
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
