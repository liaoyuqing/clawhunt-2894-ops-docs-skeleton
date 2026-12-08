# checks

用途：存放校验、负向自测、导出与确定性检查的真实输出，作为验收证据随仓库一起提交。

| 文件 | 生成命令 | 说明 |
| --- | --- | --- |
| committed.log | `python docs/ops/scripts/check_determinism.py --read-only --log docs/checks/committed.log` | 只读核对已入库的六份产物：字节数、sha256、PDF xref 偏移与 DOCX zip 结构，末行 `determinism=READONLY-PASS` |
| validate.log | `python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log` | 结构、命名、模板字段、日期时间、敏感信息、导出产物与清单哈希校验结果 |
| negatives.log | `python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log` | 44 条用例（2 条正向 + 42 条负向）逐条断言结果 |
| export.log | `python docs/ops/scripts/export_all.py --log docs/checks/export.log` | 三份模板导出 Word 与 PDF 的清单与字节数 |
| determinism.log | `python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log` | 两次导出的 sha256、与仓库产物的一致性、`determinism=PASS` |

`committed.log` 由 `run_all.ps1` 在导出之前生成，记录的是**提交进仓库的产物原貌**，因此它与 `determinism.log` 是两份独立证据：前者证明入库的二进制没被改写，后者证明当前环境能原样重导出。

这些文件由脚本覆盖式写入，不需要手工维护；校验或自测变红时按日志里的 `FAIL <代码>` 逐条处理。
