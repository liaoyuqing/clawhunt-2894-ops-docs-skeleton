# scripts

用途：存放文档库的校验、负向自测与导出脚本，全部为 Python 3.11+ 单文件实现，仅依赖 python-docx 与 reportlab。

| 脚本 | 作用 | 常用命令 |
| --- | --- | --- |
| validate_ops_docs.py | 校验目录结构、命名、文档头、修订记录、检查表列、演练字段、日期时间、敏感信息与导出产物 | `python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log` |
| selftest_negative.py | 在临时副本上故意改坏 26 处，逐条断言校验器必须变红（负向用例） | `python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log` |
| mdparse.py | 极简 Markdown 解析，供导出脚本共用 | 由导出脚本导入，不单独运行 |
| export_docs.py | 把一份 Markdown 导出为 Word 与 PDF | `python docs/ops/scripts/export_docs.py --template 9001` |
| export_all.py | 把三份模板批量导出并打印清单 | `python docs/ops/scripts/export_all.py --log docs/checks/export.log` |

退出码：`validate_ops_docs.py` 与 `selftest_negative.py` 通过 0、不通过 1、参数错误 2；导出脚本成功 0、失败 1。

所有路径都相对脚本自身位置推导，不依赖当前工作目录；脚本不含任何外部服务调用，可全离线复跑。
