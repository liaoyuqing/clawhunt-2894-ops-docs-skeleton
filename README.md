# 会员空间平台 · 上线文档库骨架

试运行、上线切换、回滚、值守、运维手册、应急预案与演练记录的统一文档库骨架：目录结构、命名规范、统一文档模板，以及可复跑的结构 / 命名 / 模板字段校验脚本与 Markdown 导出 Word、PDF 的工具链，导出结果经字节级确定性检查。

示例数据全部虚构，人员一律只写角色，不出现姓名、电话与邮箱。

## 1. 目录结构

```text
.
├─ README.md                     本文件：安装、运行、校验与导出命令
├─ requirements.txt              导出工具链依赖（python-docx、reportlab）
├─ .gitattributes                二进制产物与文本行尾声明（防止换行符转换破坏 PDF/DOCX）
├─ run_all.ps1                   一键：只读比对 → 导出 → 确定性检查 → 校验 → 负向自测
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
│  │  └─ scripts/                校验、负向自测、导出与确定性检查脚本
│  └─ checks/                    校验、自测、导出与确定性检查的实测输出（证据）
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

脚本依次执行：依赖自检、**只读比对**仓库内六份导出产物的字节与二进制结构（`check_determinism.py --read-only`，不覆盖任何产物）、把三份模板重新导出为 Word 与 PDF、导出确定性检查（连导两遍逐字节比对并与仓库内产物核对）、结构 / 命名 / 模板字段 / 日期时间 / 敏感信息 / 导出产物与哈希清单校验、44 条用例自测（2 条正向 + 42 条负向），最后输出汇总；全部通过时退出码 0，任一环节失败退出码 1，缺少 Python 或依赖退出码 2。实测输出见 `docs/checks/` 下五份日志。

只读比对放在导出之前，是刻意的顺序：先证明提交进仓库的产物本身合法，再重新生成。若产物被 git 的换行符转换或编辑器改写过，这一步会直接失败，而不是被随后的重新导出掩盖。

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

导出工具说明：使用开源库 `python-docx`（Word）与 `reportlab`（PDF，内置 CMap CID 字体 STSong-Light，不读系统字体文件、不联网、无外部字体依赖），纯本地转换、无需 Office、无需 pandoc。

导出结果是字节级确定的：PDF 通过 `rl_config.invariant = 1` 固定创建时间与文档 ID；DOCX 保存后由 `stabilize_docx()` 以固定条目时间戳（1980-01-01）、固定条目顺序与固定压缩级别重打包 zip，XML 内容原样搬运。同一输入、同一依赖版本下两次导出的 `.docx` 与 `.pdf` 的 sha256 均相同；`check_determinism.py` 每次运行都会重导两遍并断言这一点。

### 4.4 确定性检查（导出可复现）

```bash
python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log
```

输出含每份产物的 `size` 与 `sha256`、`CHECK docx-bytes=PASS pdf-bytes=PASS`、`COMMITTED PASS`（仓库内产物与重新导出一致）与末行 `determinism=PASS`；失败时末行为 `determinism=FAIL`、退出码 1。`--no-committed` 可跳过与仓库产物的比对。

只读模式（不导出、不写任何产物，仅核对提交进仓库的六份文件）：

```bash
python docs/ops/scripts/check_determinism.py --read-only --log docs/checks/committed.log
```

每份产物输出一行 `READONLY ARTIFACT <fmt> <文件名> size=<字节> sha256=<64 位> status=PASS`，结构合法时汇总一行 `READONLY CHECK PASS`，末行 `determinism=READONLY-PASS`（失败为 `determinism=READONLY-FAIL`，退出码 1）。结构断言不只是比对 sha256，还会真正打开文件：PDF 必须以 `%PDF-` 开头、以 `%%EOF` 结尾，且 `startxref` 记录的数字偏移处必须正好是 `xref`；DOCX 必须是合法 zip，且同时包含 `[Content_Types].xml` 与 `word/document.xml`。这样即使产物被换行符转换、被编辑器重写或被截断，也只会在只读比对处变红。

### 4.5 二进制产物与换行符

仓库自带 `.gitattributes`，显式声明 `*.pdf`、`*.docx`、`*.xlsx`、`*.pptx`、`*.zip`、`*.png`、`*.jpg`、`*.jpeg`、`*.gif`、`*.ico` 为 `binary`，禁止 git 对其做行尾转换；文本文件固定行尾：`*.ps1`、`*.cmd`、`*.bat` 为 `text eol=crlf`（Windows PowerShell 5.1 直接可用），`*.py`、`*.md`、`*.txt`、`*.log`、`*.json` 为 `text eol=lf`。

这一点对本交付是硬性要求：PDF 里记录着 `startxref` 的字节偏移，一旦被 LF→CRLF 改写，偏移全部错位，文件不再是合法 PDF；DOCX 是 zip 容器，被改写同样会损坏。若本机 `core.autocrlf=true`，缺少该文件时提交的产物就会与本地不一致。自查命令（DOCX 应显示 `i/-text w/-text`；PDF 不带 NUL，git 仍会打印 `i/lf`，判据是 `attr/-text` 且 `w/` 侧不为 `crlf`，再用 `check_determinism.py --read-only` 复核字节）：

```bash
git ls-files --eol docs/ops/00-总览/exports
```

### 4.6 导出产物哈希清单

`docs/ops/00-总览/exports/SHA256SUMS.json` 是随仓库提交的机器可读清单，逐条记录六份产物的相对路径、字节数与完整 sha256（64 位小写十六进制，LF 换行）。主校验器 `validate_ops_docs.py --check-exports` 直接读这份清单并逐份重算 sha256，**不重新导出**：

- 清单缺失、条目缺失、条目多出或无法解析 → `E01_EXPORT_MANIFEST_MISSING`；
- 字节数与清单不符 → `E02_EXPORT_SIZE_MISMATCH`；
- sha256 与清单不符 → `E03_EXPORT_HASH_MISMATCH`。

因此即使 `run_all.ps1 -SkipExport`（跳过重新导出），已入库产物被改一个字节也会被主校验器抓到。`.gitattributes` 防的是 git 自动做行尾转换，清单防的是任何来源的单字节改动（编辑器重写、外部工具搬运、传输截断）；结构断言证明文件仍是合法 PDF/DOCX，清单 sha256 证明内容与入库时逐字节相同，两层互补。产物重新导出并目视确认后，运行 `python docs/ops/scripts/update_manifest.py` 刷新清单，再用 `--check` 确认输出 `MATCH`。
## 5. 校验项与退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 全部检查通过 |
| 1 | 存在不通过项（按 `代码 文件 详情` 逐条列出） |
| 2 | 参数或环境错误 |

校验覆盖：9 个子目录与各自 README（须写明用途）、文件命名 `<编号>-<主题>-v<主>.<次>.md`（纯数字编号即买方字面形态，可加可选域前缀 `OPS-`）、编号与目录区段一致、同一编号或同名文件不得重复、文档头 6 个字段与状态 / 适用环境枚举、修订记录表 5 列（含证据链接列）、检查表 6 列与结果枚举、演练记录 6 个字段、日期 YYYY-MM-DD、时间 24 小时制且带时区、敏感信息（邮箱 / 电话 / 证件号、内网地址、密钥与鉴权头、盘符路径、40 位提交号）与导出产物存在性、文件头、字节数与 sha256（清单 `docs/ops/00-总览/exports/SHA256SUMS.json` 强制，`run_all.ps1 -SkipExport` 同样生效）。

错误码一览（`FAIL <代码> <文件> :: <详情>`）：

| 代码 | 含义 |
| --- | --- |
| S01 | 子目录缺失或多出未约定目录 |
| S02 | 子目录或其 README 缺失，或 README 未写明用途 |
| N01 / N02 | 文件名不符合命名规范 / 编号与目录区段不符 |
| N03 / N04 | 文档编号重复 / 文件名重复 |
| T01 - T03 | 文档头字段缺失、状态或适用环境超出枚举 |
| T04 / T05 | 修订记录表缺失或缺少证据链接列（每份 Markdown 都会检查，三份模板各有专门负向用例） |
| T06 / T07 | 文档头版本或编号与文件名不一致 |
| T08 | 模板缺少约定章节 |
| C01 - C03 | 检查表列不符、缺证据链接列、结果取值超出枚举 |
| D01 | 演练记录缺少约定字段 |
| DT01 - DT03 | 日期不是 YYYY-MM-DD、时间未带时区或不是 24 小时制 |
| P01 - P03 | 出现邮箱、电话、证件号样式字符串 |
| H01 - H04 | 出现内网地址、密钥或鉴权头、盘符绝对路径、40 位十六进制串 |
| E01 | 导出产物缺失，或哈希清单缺少条目 / 多出条目 / 无法解析 |
| E02 | 导出产物文件头损坏、过小，或字节数与清单不符 |
| E03 | 导出产物 sha256 与清单不符 |

## 6. 新增一份文档

1. 复制 `docs/ops/00-总览/templates/OPS-9001-通用文档模板-v1.0.md` 到目标子目录。
2. 命名为 `<区段><序号>-<主题>-v<主>.<次>.md`（推荐加可选前缀 `OPS-`，纯数字形态同样合法），区段与子目录一致（10-试运行 用 1xxx，20-上线与切换 用 2xxx，依此类推）。
3. 填写文档头、修订记录与正文；日期写 YYYY-MM-DD，时间写 24 小时制并带时区，例如 09:30 (UTC+8)。
4. 跑 `python docs/ops/scripts/validate_ops_docs.py`，退出码 0 再提交。

## 7. 依赖其他工单的接口

本单为纯文档与工具链交付，不依赖任何其他工单的业务接口；如后续文档需要引用其他工单的接口说明，在本节追加对接点（接口名、提供方、桩状态）。

## 8. 完整性校验

本仓库共 53 个受版本控制的文件（`git ls-files | Measure-Object -Line` 可复算；含 `.gitattributes` 与 `docs/checks/` 下五份实测日志）。关键文件的 SHA-256 前 16 位（小写）：

| 文件 | SHA-256 前 16 位 |
| --- | --- |
| `.gitattributes` | `bb181ce3c2e34173` |
| `docs/ops/scripts/validate_ops_docs.py` | `08a32043d5b1f10c` |
| `docs/ops/scripts/selftest_negative.py` | `b1b199704bdcba19` |
| `docs/ops/scripts/export_docs.py` | `e7704785aeb5d940` |
| `docs/ops/scripts/check_determinism.py` | `9380e6554269f63c` |
| `docs/ops/scripts/update_manifest.py` | `489cb0359c0f18a8` |
| `docs/ops/scripts/export_all.py` | `a144a45e83546294` |
| `run_all.ps1` | `19fa44074a5fa4b0` |
| `docs/ops/00-总览/templates/OPS-9001-通用文档模板-v1.0.md` | `df138db38d3e6cad` |
| `docs/ops/00-总览/templates/OPS-9002-检查表模板-v1.0.md` | `838e0854b58f3675` |
| `docs/ops/00-总览/templates/OPS-9003-演练记录模板-v1.0.md` | `339ad87bc5d2a963` |
| `docs/ops/00-总览/exports/OPS-9001-通用文档模板-v1.0.docx` | `22f4315161ae909c` |
| `docs/ops/00-总览/exports/OPS-9001-通用文档模板-v1.0.pdf` | `fdaaadbc58236ffb` |
| `docs/ops/00-总览/exports/SHA256SUMS.json` | `62b0dbf1e5c91f94` |

复核方式：`Get-FileHash -Algorithm SHA256 -LiteralPath <文件>`（或 `sha256sum <文件>`）取小写十六进制前 16 位比对；导出的六份产物可用 `python docs/ops/scripts/check_determinism.py` 重新导出并逐字节核对，输出末行为 `determinism=PASS`。

整树压缩包的字节数与 sha256 会随每次提交变化，故不写入仓库；交付正文与 `REVIEW.md` 记录最终提交的实测值，复核时按该提交从 `codeload` 下载 tar 后比对。上面的文件级锚点不随文档说明变更，可长期复核。
