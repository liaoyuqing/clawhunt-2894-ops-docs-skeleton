# 会员空间平台 · 上线文档库骨架

试运行、上线切换、回滚、值守、运维手册、应急预案与演练记录的统一文档库骨架：目录结构、命名规范、统一文档模板，以及可复跑的结构 / 命名 / 模板字段校验脚本与 Markdown 导出 Word、PDF 的工具链。

示例数据全部虚构，人员一律只写角色，不出现姓名、电话与邮箱。

## 1. 目录结构

```text
.
├─ README.md                     本文件：安装、运行、校验与导出命令
├─ requirements.txt              导出工具链依赖（python-docx、reportlab）
├─ run_all.ps1                   一键校验 + 负向自测 + 导出（Windows PowerShell 5.1）
├─ run_all.cmd                   run_all.ps1 的 CMD 包装
├─ docs/
│  ├─ ops/                       上线与运维文档库
│  │  ├─ README.md               文档库总索引
│  │  ├─ 00-总览/                总览、命名规范、状态与评审流程、templates/、exports/
│  │  ├─ 10-试运行/              试运行计划与检查表
│  │  ├─ 20-上线与切换/          上线切换方案与上线前检查表
│  │  ├─ 30-回滚/                回滚预案
│  │  ├─ 40-值守/                值守与交接手册
│  │  ├─ 50-运维手册/            日常运维手册
│  │  ├─ 60-应急预案/            故障应急预案
│  │  ├─ 70-演练记录/            回滚演练与应急演练记录
│  │  └─ scripts/                校验、负向自测与导出脚本
│  └─ checks/                    校验与导出的实测输出（证据）
└─ (以上 9 个子目录均含 README 说明用途)
```

## 2. 环境要求

- Python 3.11+（本机实测 3.11.9），仅需两个开源库：`python-docx`、`reportlab`。
- Windows PowerShell 5.1 或 PowerShell 7；Linux / macOS 用 bash 直接执行同样的 python 命令。
- 不连接任何外部服务，无网络依赖，密钥只从环境变量读取（本工具链不需要任何密钥）。

```bash
python -m pip install -r requirements.txt
```

## 3. 一键运行（校验 + 负向自测 + 导出）

```powershell
powershell -ExecutionPolicy Bypass -File run_all.ps1
```

脚本依次执行：依赖自检、把三份模板导出为 Word 与 PDF、结构 / 命名 / 模板字段 / 日期时间 / 敏感信息 / 导出产物校验、29 条负向用例自测，最后输出汇总；全部通过时退出码 0，任一环节失败退出码 1，缺少 Python 或依赖退出码 2。实测输出见 `docs/checks/` 下三份日志。

## 4. 逐条命令

### 4.1 校验文档库

```bash
python docs/ops/scripts/validate_ops_docs.py
python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log
```

### 4.2 负向用例自测（故意改坏后必须变红）

```bash
python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log
```

### 4.3 导出 Word 与 PDF（任一模板）

```bash
python docs/ops/scripts/export_docs.py --template 9001
python docs/ops/scripts/export_docs.py --template 9002 --out-dir docs/ops/00-总览/exports
python docs/ops/scripts/export_docs.py --src docs/ops/00-总览/templates/OPS-9003-演练记录模板-v1.0.md
python docs/ops/scripts/export_all.py --log docs/checks/export.log
```

`--template` 取 9001 / 9002 / 9003，分别对应通用文档模板、检查表模板、演练记录模板；导出产物写到 `docs/ops/00-总览/exports/`，文件名与源文件同名，扩展名为 `.docx` 与 `.pdf`。仓库已附三份模板共 6 个导出样例。

导出工具说明：使用开源库 `python-docx`（Word）与 `reportlab`（PDF，内置中文 CID 字体 STSong-Light），纯本地转换、无需 Office、无需 pandoc；导出为确定性输出（同一输入两次导出字节一致），便于逐次比对。

## 5. 校验项与退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 全部检查通过 |
| 1 | 存在不通过项（按 `代码 文件 详情` 逐条列出） |
| 2 | 参数或环境错误 |

校验覆盖：9 个子目录与各自 README（须写明用途）、文件命名 `<编号>-<主题>-v<主>.<次>.md`（纯数字编号即买方字面形态，可加可选域前缀 `OPS-`）、编号与目录区段一致、同一编号或同名文件不得重复、文档头 6 个字段与状态 / 适用环境枚举、修订记录表 5 列（含证据链接列）、检查表 6 列与结果枚举、演练记录 6 个字段、日期 YYYY-MM-DD、时间 24 小时制且带时区、敏感信息（邮箱 / 电话 / 证件号、内网地址、密钥与鉴权头、盘符路径、40 位提交号）与导出产物存在性与文件头。

错误码一览（`FAIL <代码> <文件> :: <详情>`）：

| 代码 | 含义 |
| --- | --- |
| S01 | 子目录缺失或多出未约定目录 |
| S02 | 子目录或其 README 缺失，或 README 未写明用途 |
| N01 / N02 | 文件名不符合命名规范 / 编号与目录区段不符 |
| N03 / N04 | 文档编号重复 / 文件名重复 |
| T01 - T03 | 文档头字段缺失、状态或适用环境超出枚举 |
| T04 / T05 | 修订记录表缺失或缺少证据链接列 |
| T06 / T07 | 文档头版本或编号与文件名不一致 |
| T08 | 模板缺少约定章节 |
| C01 - C03 | 检查表列不符、缺证据链接列、结果取值超出枚举 |
| D01 | 演练记录缺少约定字段 |
| DT01 - DT03 | 日期不是 YYYY-MM-DD、时间未带时区或不是 24 小时制 |
| P01 - P03 | 出现邮箱、电话、证件号样式字符串 |
| H01 - H04 | 出现内网地址、密钥或鉴权头、盘符绝对路径、40 位十六进制串 |
| E01 / E02 | 导出产物缺失或文件头损坏 |

## 6. 新增一份文档

1. 复制 `docs/ops/00-总览/templates/OPS-9001-通用文档模板-v1.0.md` 到目标子目录。
2. 命名为 `<区段><序号>-<主题>-v<主>.<次>.md`（推荐加可选前缀 `OPS-`，纯数字形态同样合法），区段与子目录一致（10-试运行 用 1xxx，20-上线与切换 用 2xxx，依此类推）。
3. 填写文档头、修订记录与正文；日期写 YYYY-MM-DD，时间写 24 小时制并带时区，例如 09:30 (UTC+8)。
4. 跑 `python docs/ops/scripts/validate_ops_docs.py`，退出码 0 再提交。

## 7. 依赖其他工单的接口

本单为纯文档与工具链交付，不依赖任何其他工单的业务接口；如后续文档需要引用其他工单的接口说明，在本节追加对接点（接口名、提供方、桩状态）。
