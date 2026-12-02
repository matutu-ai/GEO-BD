# GEO-BD

GEO-BD 是企业 GEO 前诊断引擎，不是企业背调工具，也不是 GEO 执行系统。它的核心价值是：在正式优化前，先判断这家客户是否值得做、客户在 AI 中如何被理解，以及是否存在影响优化效果的负面或信任风险。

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

**做前初诊版（默认）**只要求客户名称，官网可选。现有 Standard 初诊入口生成一页结论卡：先形成客户定位候选，再给出 AI 理解、训练前核对及风险提示：

只有名称或主体、负面证据尚不足时，结论允许“可以继续接洽，暂缓正式 GEO 优化”；这不等于认定客户有负面或不值得合作。报告应把缺少的主体资料、负面核查和真实 AI 基线列为下一步，不把推演分数当作实测。

```text
主体与公开来源是否对应
→ 初步定位及依据
→ AI 当前理解与交叉判断
→ 训练前可用和待确认的内容
→ 负面状态及后续合作判断
```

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

未跟踪的 `geo-account-precheck-rs/` 不属于本阶段范围，也不是标准实现来源。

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

核心代码位于 `geo-account-precheck/`。不得提交客户资料、生成报告或本地构建产物。

## 入口纪律

当前唯一推荐的 Python 运行入口是：

```bash
cd geo-account-precheck
python3 scripts/run_diagnostic.py \
  --input tests/fixtures/sample_company.json \
  --summary \
  --offline
```

需要直接得到“是否建议进行 GEO 优化”的初始判断时，使用独立的 Standard 入口：

```bash
cd geo-account-precheck
python3 scripts/run_initial_diagnostic.py \
  --input tests/fixtures/sample_company.json \
  --offline
```

只提供公司名称时可运行初诊；提供官网或公开来源 URL 后，页面标题和描述会作为观察证据，页面出现公司全称且有描述时形成待核实定位候选：

```bash
python3 scripts/run_initial_diagnostic.py \
  --company "广东创意科技有限公司" \
  --source-url "https://example.com" \
  --research-mode external
```

当前入口不会自动发现官网或查询 AI 平台，也不会把未执行的行政、失信、质量或舆情核查改写为“无负面”。

该入口优先输出 `RECOMMEND`、`CONDITIONAL` 或 `NOT_RECOMMENDED`，没有执行负面核查时，
结论必须保持 `CONDITIONAL`。

根目录 `main.py`、`geo-account-precheck/main.py` 和其他脚本均为 Legacy 兼容入口或
辅助工具，不能据此判断 Standard 合同已经接入。Rust 目录也不是当前标准实现来源。
