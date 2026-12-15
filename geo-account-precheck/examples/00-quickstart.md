# 一页客户初诊（Standard）

以下命令均在 `geo-account-precheck/` 目录执行，使用模拟数据。

## 1. 看结论

```bash
python3 scripts/run_initial_diagnostic.py --input examples/01-quickstart.json --offline
```

先看能否继续接洽、正式优化还缺什么，再核对企业定位、负面情况与 AI 记录。
样例可以继续接洽，正式优化需要等待核验。未实测的项目保留未知状态。

## 2. 导出并校验

```bash
python3 scripts/run_initial_diagnostic.py \
  --input examples/01-quickstart.json --offline \
  --output reports/quickstart.md --json reports/quickstart.json
python3 scripts/validate_diagnostic.py --input reports/quickstart.json
```

`quickstart.md` 是一页初诊，`quickstart.json` 用于核对证据和判断。校验通过只说明结构符合合同。

## 3. 换成客户资料

```bash
python3 scripts/run_initial_diagnostic.py --company "示例自动化设备公司" --offline
```

有官网时用 `--website` 指定网址，并将 `--offline` 换成 `--research-mode external`。
保留核查来源、平台、原始问句和回答，供后续同题复测。请将客户资料与导出结果保存在仓库外或本地忽略目录中。
