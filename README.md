# GEO-BD

企业 GEO 前诊断工具与 Codex Skill，核对客户定位、AI 认知和负面风险，给出合作与优化建议。

## 快速开始（Standard）

客户初诊只使用 `run_initial_diagnostic.py`。从仓库根目录进入 Python 项目，用模拟数据查看一页判断。

```bash
cd geo-account-precheck
python3 scripts/run_initial_diagnostic.py --input tests/fixtures/sample_company.json --offline
```

样例结论是“可以继续接洽，暂缓正式 GEO 优化”。样例没有完成负面核查，也没有 AI 实测记录。

只有公司名时，在同一目录运行以下命令。可将示例名称替换为客户全称。

```bash
python3 scripts/run_initial_diagnostic.py --company "示例自动化设备公司" --offline
```

已有官网时，用 `--website` 指定网址，使用 `--research-mode external` 代替 `--offline`。
网页标题和描述可作为待核实的定位线索。当前工具不会自动发现官网、查询 AI 平台或完成全网负面核查。
未核查时不能说“无负面”。[查看导出与校验示例](geo-account-precheck/examples/00-quickstart.md)。

## 唯一产品边界

标准主链固定为：

```text
客户输入 / 公开事实
→ 主体识别与公开信息采集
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

职责边界固定为：

```text
GEO-BD：事实 → 判断 → 根因 → 处方
GEO：关键词 → 画像 → 内容 → 发布 → 运营 → 复测执行
```

GEO-BD 可以自动采集公开线索并形成前诊断，但不得把搜索不到写成没有负面。JEV 只能辅助判断已采集状态，不能替代证据核验或覆盖硬规则。

GEO-BD 不得自动生成关键词、画像、内容、发布计划、媒体投放计划、目标市场
Query 或固定 30/60/90 天运营计划。Reporting 只能投影已存在的诊断结果，不能
二次诊断、重新评分、生成 Gap 或产生新的业务判断。

## 两种对外交付

**做前初诊版（默认）** 输入公司名即可，官网可选。先给合作建议和负面情况，再说明企业定位、实力、产品或服务特点，以及 AI 回答与真实业务的差别。最后给一个优先核对的方向和最多三项待办。详见[初诊输入与示例](geo-account-precheck/README.md#当前程序的对外报告)。

只有名称或核查不足时，可继续接洽，暂缓正式 GEO 优化。缺少真实 AI 回答时写明未实测。企业自述和竞品差异均需证据支持，已确认的重大负面优先于业务机会。

**深度诊断版**须先有主体核验、真实 AI 回答存档和负面检索记录，才可在初诊结论后展开认知偏差、可见性、信源和可比竞品。定量指标还须有固定测试口径、样本和分母；缺失时只做定性分析或标记未测。其框架见 [深度版报告模板](skills/geo-bd-diagnostic-skill/references/deep-report-template.md)。当前没有深度版自动生成入口或独立机器投影，不宣称深度版已自动实测。

客户定位必须回答“这家公司是谁、主要做什么、服务谁、核心场景是什么”。负面内容判断
必须区分 `CONFIRMED_NEGATIVE`、`POTENTIAL_NEGATIVE`、`NO_CONFIRMED_NEGATIVE`、
`NOT_RUN` 和 `INSUFFICIENT_DATA`，不能把“没有查到”写成“没有负面”。多套评分、多套
Gap、九大画像、关键词矩阵、内容矩阵、Agent 过程和大量 JSON 信息都不得出现在初诊报告中；深度版也不能用推演分数冒充实测。

## 唯一标准诊断合同

标准合同是
[geo-account-precheck/schemas/diagnostic.schema.json](geo-account-precheck/schemas/diagnostic.schema.json)。
顶层严格分离：

- `facts`
- `evidence_verification`
- `diagnostic_measurements`
- `judgments`
- `root_causes`
- `prescriptions`
- `report_projection`（当前初诊程序唯一对外机器投影：优化决策、客户定位与负面内容判断）

强制引用链：

```text
Judgment ──→ Fact ID 或 Diagnostic Metric ID
Root Cause ──→ Judgment ID
Prescription ──→ Root Cause ID
```

允许的统一状态只有：`VERIFIED`、`OBSERVED`、`PROVIDED`、`INFERRED`、
`UNKNOWN`、`NOT_RUN`、`INSUFFICIENT_DATA`。未知或未执行的指标值必须是
`null`，不得自动变成 `0` 或 `100`。

## 当前迁移状态

阶段 0 只冻结边界、合同和测试；当前新增的 Standard 适配器独立于旧 Pipeline。现有 Python 主链仍可能
输出旧 V2/V3 20 块结构并包含越界能力；该旧结构仅由
`geo-account-precheck/schemas/diagnostic-legacy.schema.json` 描述，不是标准合同。
旧模块本阶段不删除、不迁移，下一阶段才允许断开。

本地忽略的 `geo-account-precheck-rs/` 不属于本阶段范围，也不是标准实现来源。

## 阅读与验证

先读 [ARCHITECTURE.md](ARCHITECTURE.md)，确认当前哪些是 Standard 定义、哪些是
Legacy 实现、哪些是未纳入主链的 Rust 平行目录。

1. [LEARN.md](LEARN.md)：最短学习路径与模块责任。
2. [geo-account-precheck/AGENTS.md](geo-account-precheck/AGENTS.md)：修改约束。
3. [geo-account-precheck/SKILL.md](geo-account-precheck/SKILL.md)：Engine Skill。
4. [skills/geo-bd-diagnostic-skill/SKILL.md](skills/geo-bd-diagnostic-skill/SKILL.md)：诊断 Skill。

阶段 0 验证命令：

```bash
cd geo-account-precheck
python3 -m pytest -q tests/test_product_boundary_contract.py
python3 -m pytest -q
```

GitHub Actions 在推送和拉取请求时执行这两条命令。第一条检查 Standard 合同，第二条也覆盖旧版兼容行为。

客户原始资料和自定义文件名的报告请放在仓库外或 `output/` 中。Git 已忽略常用导出文件名、交接笔记和本地 Rust 目录，无法凭文件名识别所有客户资料。

## 旧版兼容

`run_diagnostic.py`、`run_diagnosis.py`、`run_geo_bd_diagnostic.py`、`generate_precheck.py`、`build_ai_learning_pack.py` 和两处 `main.py` 仅供内部回归。
运行时必须显式传入 `--legacy-ack`。报告开头标注 `LEGACY / 非 Standard`，不得用于客户交付。
[查看兼容入口和回归命令](ARCHITECTURE.md#入口规则)。
