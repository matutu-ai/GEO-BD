# 做前初诊版｜客户初始定位判断

> 最终用户报告控制在一页左右。只投影标准诊断合同中的既有结论，不在模板层新增判断。

合作建议：{{ cooperation_decision.recommendation }}；{{ cooperation_decision.geo_status }}

主体核对：{{ customer_positioning.identity_summary }}

定位状态：{{ customer_positioning.status }}

初步定位：{{ customer_positioning.one_sentence }}

定位依据：{{ customer_positioning.source_urls }}

AI 当前理解：{{ cooperation_decision.ai_positioning.summary }}

交叉判断：{{ customer_positioning.ai_comparison }}

训练前建议：{{ customer_positioning.training_guidance }}

负面情况：{{ negative_content_assessment.summary }}

待确认：{{ cooperation_decision.next_actions }}

{{ negative_content_assessment.findings }}

> 有负面线索时列出来源、平台、时间和严重性；没有核查只能写“尚未核查”或“证据不足”。

> 只有名称、主体待核实或负面核查不足时，合作建议为“可以继续接洽，暂缓正式 GEO 优化”；AI 无真实原始回答时写“未实测”。这个判断不等于已发现负面，也不等于客户不值得合作。

> 资料达到深度诊断的实测门槛且用户需要展开时，另按 [deep-report-template.md](deep-report-template.md) 编制；本页不展示推演评分。
