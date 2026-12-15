# GEO-BD 项目地图

本文件只描述当前仓库的真实状态，避免把“标准合同”误读成“标准实现已经完成”。

## 一句话结论

当前仓库是一个处于迁移期的客户前置诊断项目，核心是客户主体/基础情况、核心定位与负面内容核查；JEV 作为可选的结构化判断层，不作为证据来源。

- Python Legacy Pipeline 仍是现有业务主链；新增的 `scripts/run_initial_diagnostic.py` 通过独立适配器投影 Standard 初始判断。
- `diagnostic.schema.json` 是已经冻结的 Standard 合同，由 Schema、边界测试、文档和初始判断适配器共同落地；旧 Pipeline 仍不直接输出 Standard 合同。
- Rust 是未跟踪的平行重写，当前不是标准实现来源。

## 分层结构

```text
用户入口与说明
├── README.md / LEARN.md
├── main.py                         根目录 Legacy 启动器
├── geo-account-precheck/main.py    Python Legacy 启动器
└── skills/geo-bd-diagnostic-skill/ 外部诊断 Skill 包

Python Legacy 实现
└── geo-account-precheck/
    ├── engine/pipeline.py          当前实际诊断主链
    ├── engine/reporting/            多级 Legacy 报告与报告层判断
    ├── agents/                     历史 Agent 适配层
    ├── scripts/                    CLI、兼容入口和辅助工具
    ├── schemas/                    Standard、Legacy 及历史子合同
    └── tests/                      当前回归与边界测试

Standard 合同定义
├── geo-account-precheck/schemas/diagnostic.schema.json
├── skills/geo-bd-diagnostic-skill/references/diagnostic-contract.md
├── geo-account-precheck/engine/standard_projection.py
├── geo-account-precheck/scripts/run_initial_diagnostic.py
└── geo-account-precheck/tests/test_product_boundary_contract.py

可选判断服务
└── JEV MCP                         对已采集状态做类型化辅助判断；失败回退规则判断

Rust 平行实现（未纳入当前主链）
└── geo-account-precheck-rs/
    ├── src/                         独立 Pipeline、评分和报告模型
    ├── tests/                       独立 Rust 测试
    └── target/                      本地构建产物，不属于仓库内容
```

## 当前应该怎么运行

### 运行初始优化判断

```bash
cd geo-account-precheck
python3 scripts/run_initial_diagnostic.py \
  --input tests/fixtures/sample_company.json \
  --offline
```

该入口输出是否建议优化、客户定位、负面内容状态和阻塞因素；Legacy Score 只作为输入背景，
不作为客户主结论。

### 验证 Standard 合同

```bash
cd geo-account-precheck
python3 -m pytest -q tests/test_product_boundary_contract.py
```

这只验证合同、引用链和边界规则，不代表当前 Pipeline 已输出 Standard 合同。

### 运行全量回归

```bash
cd geo-account-precheck
python3 -m pytest -q
```

### Rust 当前定位

Rust 目录可以单独运行自己的测试，但不能被当作 Python 的替代入口，也不能被称为
Standard 实现。正式纳入主链前，必须先完成 Golden Case、输出合同、状态语义和
未知值处理的一致性验收。

## 入口规则

| 入口 | 当前定位 | 是否 Standard |
|---|---|---:|
| `geo-account-precheck/scripts/run_initial_diagnostic.py` | Standard 初始优化判断适配器 | 是 |
| `geo-account-precheck/scripts/run_diagnostic.py` | Python Legacy 主入口 | 否 |
| `scripts/run_geo_bd_diagnostic.py` | Legacy V1 报告 | 否 |
| `geo-account-precheck/main.py` | Legacy 兼容启动器 | 否 |
| 根目录 `main.py` | Legacy 兼容启动器 | 否 |
| `scripts/build_ai_learning_pack.py` | Legacy 报告再导出 | 否 |
| `scripts/run_diagnosis.py` | 兼容别名 | 否 |
| `scripts/generate_precheck.py` | 历史前置资料/报告工具 | 否 |
| `geo-account-precheck-rs/` | 未跟踪平行实现 | 否 |

### 内部回归（Legacy）

```bash
cd geo-account-precheck
python3 scripts/run_diagnostic.py --legacy-ack \
  --input tests/fixtures/sample_company.json \
  --summary \
  --offline
```

旧版诊断和再导出命令都要求完整的 `--legacy-ack`。省略时退出码为 2，不读取客户输入或写入报告。
报告及终端摘要标注 `LEGACY / 非 Standard`。JSON 用首字段 `legacy_notice` 保留合法格式。
旧版 Schema 允许读取没有标记的历史文件。不得把旧版结果当作客户初诊。

## 下一阶段的唯一收敛目标

继续收敛 Standard 输出链，先回答客户主体与初步定位，再对照 AI 认知、提示训练前待核实项；负面与优化判断随后展示：

```text
输入 → 公开信息采集 → Facts → Evidence → Measurements → AI 基线 → JEV（可选）→ Judgments
     → Root Causes → Prescriptions → report_projection
```

Legacy 入口和历史报告必须明确标注 Legacy，不能继续作为 Standard 客户主结论对外宣传。
