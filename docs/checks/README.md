# checks

用途：存放校验、负向自测、导出与确定性检查的真实输出，作为验收证据随仓库一起提交。

| 文件 | 生成命令 | 说明 |
| --- | --- | --- |
| validate.log | `python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log` | 结构、命名、模板字段、日期时间、敏感信息与导出产物校验结果 |
| negatives.log | `python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log` | 37 条用例（2 条正向 + 35 条负向）逐条断言结果 |
| export.log | `python docs/ops/scripts/export_all.py --log docs/checks/export.log` | 三份模板导出 Word 与 PDF 的清单与字节数 |
| determinism.log | `python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log` | 两次导出的 sha256、与仓库产物的一致性、`determinism=PASS` |

这些文件由脚本覆盖式写入，不需要手工维护；校验或自测变红时按日志里的 `FAIL <代码>` 逐条处理。
