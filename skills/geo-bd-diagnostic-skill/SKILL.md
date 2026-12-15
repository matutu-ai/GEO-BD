---
name: geo-bd-diagnostic-skill
description: 为企业 GEO 合作做前诊断生成一页初诊版，或在有真实 AI 采样与可追溯信源时编制深度诊断版。用于判断客户定位、负面风险和是否适合推进优化；不生成 GEO 执行物。
---

# GEO-BD Diagnostic Skill

## Purpose

GEO-BD 是轻量企业 GEO 快速诊断入口，不是背调平台或内容生产工具。它内部负责：

```text
事实 → 判断 → 根因 → 处方
```

先说明能否继续接洽和能否启动正式优化，再说明风险、客户定位、实力依据、差异化线索和 AI 认知。后续选词、画像、内容、发布、运营和复测由 GEO 执行。

## 两种交付版本

- **做前初诊版（默认）**：客户只给公司名、品牌或可选官网时使用。输出一页结论卡，优先回答主体、定位、AI 当前理解、负面状态和是否建议合作。按 [references/report-template.md](references/report-template.md) 展示；现有 `scripts/run_initial_diagnostic.py` 只支持此版的 Standard 初始判断。缺少真实 AI 观察或负面核查时如实标记未执行，不升级为深度版。
- **深度诊断版（有证据后）**：先完成初诊，再有可追溯的真实 AI 回答、固定测试口径、客户主体核验和负面检索记录时使用。按 [references/deep-report-template.md](references/deep-report-template.md) 编制；可分析认知偏差、提及与推荐、信源结构和竞品，定量指标须有样本、分母及来源。当前没有自动生成深度版的程序入口或独立 Schema 投影，不能称为已实测的自动报告。

用户没有指定版本时，资料不足则只做初诊；资料充足也先给初诊结论，再按需展开深度版。两版都不用推演数字冒充实测。

初诊必须区分**继续接洽**与**启动正式优化**：只有公司名、主体未核实或负面核查未完成时，可建议继续接洽并列明核验条件，但不得给出无条件优化建议，也不得因资料不足直接判为“不值得合作”。第三方营销页或招聘页只提供定位线索，不能单独证明主体、医疗资质或“没有负面”；名称不一致时先核对对应关系。缺少原始 AI 回答时明确写“未实测”，旧报告中的推演数值不能作为当前基线。

## Standard Workflow

```text
客户输入 / 公开事实
→ Facts
→ Evidence Verification
→ Diagnostic Measurements
→ AI 基线观察
→ 可选 JEV 结构化判断
→ Judgments
→ Root Causes
→ Prescriptions
→ Report Projection
```

执行规则：

1. 只采集客户明确提供、公开来源记录或真实观察到的资料。
2. 每条 Fact 都保留来源 ID；无法确认的内容使用 `UNKNOWN`。
3. Evidence Verification 记录核验方法、来源、冲突和结论。
4. Diagnostic Measurement 必须引用 Fact 或 Evidence；AI 基线观察必须来自真实观察或明确提供的记录。
5. JEV 只能对已采集状态做窄问题、类型化判断，不是证据来源；调用失败时回退到确定性规则。
6. Judgment 必须引用 Fact ID 或 Diagnostic Metric ID；JEV 不能推翻重大负面、主体歧义或未完成核查的硬规则。
7. Root Cause 必须引用 Judgment ID。
8. Prescription 必须引用 Root Cause ID。
9. Report Projection 只能读取和展示上述结果。

缺少依据时停止推导；不得为了报告完整而补写判断或处方。

内部 Facts、Evidence、Measurements、Judgments、Root Causes、Prescriptions 不直接
展示给最终用户。

## Automated Pre-diagnostic

客户只需提供公司名，可选官网。先核对主体与公开业务来源，再给出主营业务、产品/服务和目标客户的定位候选；将实际 AI 观察与候选定位比较。若没有可追溯业务来源或真实 AI 观察，明确写待核实，不把公司名、网页宣传语或 AI 描述直接当作训练事实。当前程序入口仅抓取已提供的 URL，尚未自动发现官网或查询 AI 平台；执行本 Skill 时可人工采集并记录真实来源。强负面关键词只能形成 `POTENTIAL_NEGATIVE` 待核验线索；“未搜索到”不得改写为“没有负面”。具体 JEV 边界见 [references/jev-integration.md](references/jev-integration.md)。

## 如何结合企业实力和 AI 表现

1. 先记录 AI 原始回答（如能取得），再交叉核对公司、品牌、产品与实际客户，避免把营销方案的目标当作当前 AI 认知。多条业务并行时，分别核实渠道采购、代工或零售等目标。主推方向不明，只追问影响判断的关键一项。
2. 从登记公示、交付记录、资质或检测报告中选最能证明业务能力的一项，说明它具体支持什么。抽检要看企业所在表格和批次，合格批次不能用来排除其他负面。把同名企业、未核实线索与已确认事件分开。
3. 提炼一项对目标客户有意义的产品或服务特点。企业自述标为待核实。没有同品类、同市场的可比依据时不声称领先。比一家竞品早不能证明行业首创，成分检测不能证明健康功效。把需要补的原件或案例列入待确认。
4. 把业务事实和同题回答并排核对，区分主体混淆、描述错误、遗漏、仅用别称和暂无证据。竞品仅比较相同问句、平台、时段下的原始记录。缺少实测时，给出最值得验证的一个方向，不推断曝光不足或优化收益。
5. 已确认的重大风险优先。不得以资质、荣誉或潜在机会抵消风险。只有核验、定位、负面核查及可追溯 AI 记录足够时才建议正式推进。JEV 仅辅助复核已有证据。

## 初诊版输出

```text
客户与合作建议
负面情况及依据
企业定位（主体、品牌、主营产品、客户与场景）
企业实力与差异化线索
AI 当前理解与优化机会
训练前建议
待确认（最多三项）
```

初诊报告控制在一页左右。两版均不以综合评分作为主结论，并禁止展示未经实测的分数、Gap、九大画像、关键词矩阵、内容矩阵、
30/60/90 天计划、技术 Schema、Agent 运行过程或大段 JSON。

## Forbidden Outputs

本 Skill 不得生成：

- 关键词或关键词扩展
- 用户画像、客户画像、内容画像或搜索画像
- 内容、标题、文章、FAQ 或脚本
- 发布计划或固定 30/60/90 天运营计划
- 媒体投放计划
- 目标市场 Query
- GEO 运营和复测执行结果

外部真实测试 Query 可以作为 `PROVIDED` 或 `OBSERVED` Fact 使用，但不能由 GEO-BD
自动生成。

## Diagnostic Contract

唯一标准 Schema 是：

`../../geo-account-precheck/schemas/diagnostic.schema.json`

标准顶层是内部合同；其中只有 `report_projection` 是当前初诊程序的用户可见投影。深度版是后续有证据时的编制规范，不改变现有机器合同：

```text
contract_version
meta
facts
evidence_verification
diagnostic_measurements
judgments
root_causes
prescriptions
report_projection
```

完整结构、ID 规则、状态矩阵和引用要求见
[references/diagnostic-contract.md](references/diagnostic-contract.md)。需要检查字段或扩展输出
时必须先读该文件。

## Status Vocabulary

唯一允许状态：

```text
VERIFIED
OBSERVED
PROVIDED
INFERRED
UNKNOWN
NOT_RUN
INSUFFICIENT_DATA
```

`INFERRED` 禁止进入 Facts。`UNKNOWN`、`NOT_RUN`、`INSUFFICIENT_DATA` 对应的
Diagnostic Measurement 值必须是 `null`，不得自动变成 `0` 或 `100`。

## Report Boundary

报告层只做投影：字段映射、分组、展示裁剪和格式转换。报告层不得重新评分、生成
Gap、形成新 Judgment、定位新 Root Cause、生成新 Prescription 或修改优先级。

## Legacy Transition

阶段 0 仅冻结合同，当前 Python Pipeline 和 V1/V2/V3 兼容输出仍然保留。旧输出使用
`../../geo-account-precheck/schemas/diagnostic-legacy.schema.json`，不能作为标准合同样例。
`references/diagnostic-output.schema.json` 是 Legacy 兼容资料；
`references/report-template.md` 是当前初诊展示模板。不得把 Legacy 输出或深度版规范
误写成已接入 Standard 的自动输出。
