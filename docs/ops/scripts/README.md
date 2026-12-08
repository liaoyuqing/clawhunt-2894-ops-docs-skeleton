# scripts

用途：存放文档库的校验、负向自测、导出与确定性检查脚本，全部为 Python 3.11+ 单文件实现，仅依赖 python-docx 与 reportlab。

| 脚本 | 作用 | 常用命令 |
| --- | --- | --- |
| validate_ops_docs.py | 校验目录结构、命名、文档头、修订记录、检查表列、演练字段、日期时间、敏感信息、导出产物与 SHA256SUMS.json 哈希清单 | `python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log` |
| selftest_negative.py | 逐条改坏临时副本并断言校验器命中指定错误码；含三份模板各删一次证据链接列、产物篡改后确定性检查必须失败 | `python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log` |
| mdparse.py | 极简 Markdown 解析，供导出脚本共用 | 由导出脚本导入，不单独运行 |
| export_docs.py | 把一份 Markdown 导出为 Word 与 PDF | `python docs/ops/scripts/export_docs.py --template 9001` |
| export_all.py | 把三份模板批量导出并打印清单 | `python docs/ops/scripts/export_all.py --log docs/checks/export.log` |
| update_manifest.py | 扫描 exports 下六份产物，重写 SHA256SUMS.json；`--check` 只比对不写，清单过期退出 1 | `python docs/ops/scripts/update_manifest.py`<br>`python docs/ops/scripts/update_manifest.py --check` |
| check_determinism.py | 连导两遍比对 docx/pdf 的 sha256，并核对仓库内产物；`--read-only` 不导出、只校验已入库产物的字节与二进制结构（PDF `startxref` 偏移、DOCX zip）；失败退出 1 | `python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log`<br>`python docs/ops/scripts/check_determinism.py --read-only --log docs/checks/committed.log` |

退出码：`validate_ops_docs.py` 与 `selftest_negative.py` 通过 0、不通过 1、参数错误 2；导出与确定性检查脚本成功 0、失败 1。

所有路径都相对脚本自身位置推导，不依赖当前工作目录；脚本不含任何外部服务调用，可全离线复跑。
