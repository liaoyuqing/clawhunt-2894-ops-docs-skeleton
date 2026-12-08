#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docs/ops 文档库校验器：目录结构、命名、模板字段、日期时间、敏感信息与导出产物。

用法:
  python docs/ops/scripts/validate_ops_docs.py
  python docs/ops/scripts/validate_ops_docs.py --check-exports --log docs/checks/validate.log
  python docs/ops/scripts/validate_ops_docs.py --root <另一个 ops 目录> --no-hygiene
"""
import argparse
import hashlib
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

OPS_DIRS = ['00-总览', '10-试运行', '20-上线与切换', '30-回滚', '40-值守',
            '50-运维手册', '60-应急预案', '70-演练记录', 'scripts']
SEGMENT = {'00-总览': '0', '10-试运行': '1', '20-上线与切换': '2', '30-回滚': '3',
           '40-值守': '4', '50-运维手册': '5', '60-应急预案': '6', '70-演练记录': '7'}
TEMPLATE_DIR = 'templates'
HEADER_FIELDS = ['文档编号', '版本', '状态', '负责角色', '评审角色', '适用环境']
STATUS_ENUM = ['草稿', '评审中', '已发布', '已废止']
ENV_ENUM = ['试运行', '生产']
REV_COLUMNS = ['版本', '日期', '修订角色', '修订说明', '证据链接']
REV_REQUIRED = ['版本', '日期', '修订说明']
CHECK_COLUMNS = ['编号', '检查项', '负责角色', '判定方式', '结果', '证据链接']
CHECK_RESULTS = ['通过', '不通过', '不适用']
DRILL_FIELDS = ['演练目标', '场景', '开始与结束时间', '步骤与实际耗时', '是否达标', '问题与改进项']
REQUIRED_SECTIONS = ['适用范围', '前置条件', '正文', '附录']
TEMPLATE_NUMBERS = ['9001', '9002', '9003']
MANIFEST_NAME = 'SHA256SUMS.json'
SHA256_RE = re.compile(r'^[0-9a-f]{64}$')

NAME_RE = re.compile(r'^(OPS-)?([0-9]{4})-(.+)-v([0-9]+)\.([0-9]+)\.md$')
TIME_RE = re.compile(r'(?<![0-9])([01]?[0-9]|2[0-3]):([0-5][0-9])(?![0-9:])')
TZ_RE = re.compile(r'(UTC\s*[+-]\s*[0-9]{1,2}|GMT\s*[+-]\s*[0-9]{1,2}|Asia/[A-Za-z_]+|CST|JST)')
DATE_BAD = re.compile(r'([12][0-9]{3})[/.]([0-9]{1,2})[/.]([0-9]{1,2})|([0-9]{1,2})/([0-9]{1,2})/([12][0-9]{3})')
EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
PHONE_RE = re.compile(r'(?<![0-9])1[3-9][0-9]{9}(?![0-9])|(?<![0-9])400[- ]?[0-9]{3}[- ]?[0-9]{4}(?![0-9])')
ID_RE = re.compile(r'(?<![0-9])[0-9]{17}[0-9Xx](?![0-9])')
IPV4_RE = re.compile(r'(?<![0-9])([0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9])')
LOCAL_RE = re.compile(r'\b(local)[-_]?(host)\b', re.IGNORECASE)
SECRET_RE = re.compile(r'\bcph[_]\w|[Bb][e]arer\s+[A-Za-z0-9._-]{12,}')
ABS_PATH_RE = re.compile(r'(?<![A-Za-z0-9+.-])[A-Za-z]:[\\/]')
SHA40_RE = re.compile(r'\b[0-9a-f]{40}\b')

TEXT_EXT = ('.md', '.txt', '.py', '.ps1', '.cmd', '.bat', '.json', '.yml', '.yaml', '.ini', '.cfg', '.log', '.csv')
SKIP_DIRS = ('.git', '__pycache__', '.venv', 'venv', 'node_modules')


def read_text(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as handle:
        return handle.read()


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)


def rel_path(root, path):
    return os.path.relpath(path, root).replace(os.sep, '/')


def show_path(path):
    """打印用路径：相对当前工作目录，避免把盘符写进日志。"""
    try:
        rel = os.path.relpath(path)
    except ValueError:
        rel = os.path.basename(path)
    return rel.replace(os.sep, '/')


def md_files(root):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.lower().endswith('.md'):
                found.append(os.path.join(dirpath, name))
    return found


def split_row(line):
    text = line.strip()
    if text.startswith('|'):
        text = text[1:]
    if text.endswith('|'):
        text = text[:-1]
    return [cell.strip() for cell in text.split('|')]


def is_sep(line):
    cells = split_row(line)
    return bool(cells) and all(re.fullmatch(r':?-{2,}:?', cell) for cell in cells)


def tables(text):
    lines = text.splitlines()
    result = []
    index = 0
    while index < len(lines):
        if lines[index].strip().startswith('|'):
            block = []
            while index < len(lines) and lines[index].strip().startswith('|'):
                block.append(lines[index])
                index += 1
            if len(block) >= 2 and is_sep(block[1]):
                header = split_row(block[0])
                rows = [split_row(item) for item in block[2:]]
                result.append((header, rows))
            continue
        index += 1
    return result


def headings(text):
    return [m.group(1).strip() for m in re.finditer(r'^#{1,6}\s+(.+)$', text, re.MULTILINE)]


def header_map(tbls):
    for header, rows in tbls:
        if len(header) != 2:
            continue
        pairs = dict((row[0], row[1]) for row in rows if len(row) >= 2)
        if '文档编号' in pairs:
            return pairs
    merged = {}
    for header, rows in tbls:
        if len(header) != 2:
            continue
        for row in rows:
            if len(row) >= 2:
                merged.setdefault(row[0], row[1])
    return merged


def find_tables(tbls, required):
    return [(header, rows) for header, rows in tbls if all(item in header for item in required)]


def check_doc_headers(root, path, text, tbls, findings):
    rel = rel_path(root, path)
    name = os.path.basename(path)
    match = NAME_RE.match(name)
    pairs = header_map(tbls)
    for field in HEADER_FIELDS:
        if field not in pairs or not pairs[field].strip():
            findings.append(('T01_HEADER_MISSING_FIELD', rel, '文档头缺少字段或值为空: %s' % field))
    status = pairs.get('状态', '').strip()
    if status and status not in STATUS_ENUM:
        findings.append(('T02_BAD_STATUS', rel, '状态不在枚举内: %s' % status))
    env = pairs.get('适用环境', '').strip()
    if env and env not in ENV_ENUM:
        findings.append(('T03_BAD_ENV', rel, '适用环境不在枚举内: %s' % env))
    revision = find_tables(tbls, REV_REQUIRED)
    if not revision:
        findings.append(('T04_REVISION_TABLE', rel, '未找到修订记录表（缺少 版本/日期/修订说明 列）'))
    else:
        for header, _rows in revision:
            missing = [item for item in REV_COLUMNS if item not in header]
            if missing:
                findings.append(('T05_REV_EVIDENCE_COLUMN', rel, '修订记录表缺少列: %s' % ', '.join(missing)))
    if match:
        _prefix, file_number, _topic, major, minor = match.groups()
        doc_number = pairs.get('文档编号', '').strip()
        doc_digits = re.sub(r'^OPS-', '', doc_number, flags=re.IGNORECASE)
        if doc_number and doc_digits != file_number:
            findings.append(('T07_NUMBER_MISMATCH', rel,
                             '文档编号 %s 与文件名编号 %s 不一致' % (doc_number, file_number)))
        doc_version = pairs.get('版本', '').strip().lstrip('vV')
        file_version = '%s.%s' % (major, minor)
        if doc_version and doc_version != file_version:
            findings.append(('T06_VERSION_MISMATCH', rel,
                             '文档头版本 %s 与文件名 v%s 不一致' % (pairs.get('版本', ''), file_version)))


def check_templates(root, path, text, tbls, findings):
    rel = rel_path(root, path)
    name = os.path.basename(path)
    match = NAME_RE.match(name)
    if not match or match.group(2) not in TEMPLATE_NUMBERS:
        return
    titles = headings(text)
    for section in REQUIRED_SECTIONS:
        if section not in titles:
            findings.append(('T08_MISSING_SECTION', rel, '模板缺少必需章节: %s' % section))
    number = match.group(2)
    if number == '9002':
        checklists = [pair for pair in tbls if '检查项' in pair[0] or '判定方式' in pair[0]]
        if not checklists:
            findings.append(('C01_CHECK_COLUMNS', rel, '模板未包含检查表'))
        for header, rows in checklists:
            check_table(rel, header, rows, findings)
    if number == '9003':
        found = False
        for header, rows in tbls:
            if len(header) != 2:
                continue
            keys = [row[0] for row in rows if len(row) >= 2]
            if '演练目标' in keys:
                found = True
                for field in DRILL_FIELDS:
                    if field not in keys:
                        findings.append(('D01_DRILL_FIELDS', rel, '演练记录缺少字段: %s' % field))
        if not found:
            findings.append(('D01_DRILL_FIELDS', rel, '未找到演练基本信息表（缺少演练目标字段）'))


def check_table(rel, header, rows, findings):
    if header != CHECK_COLUMNS:
        findings.append(('C01_CHECK_COLUMNS', rel, '检查表列不符合规范: %s' % ' | '.join(header)))
    if '证据链接' not in header:
        findings.append(('C02_CHECK_EVIDENCE_COLUMN', rel, '检查表缺少证据链接列'))
    if '结果' in header:
        idx = header.index('结果')
        for row in rows:
            value = row[idx].strip() if idx < len(row) else ''
            if value and value not in CHECK_RESULTS:
                findings.append(('C03_CHECK_RESULT_ENUM', rel, '结果取值不在枚举内: %s' % value))


def check_all_tables(root, path, tbls, findings):
    rel = rel_path(root, path)
    for header, rows in tbls:
        if '检查项' in header:
            check_table(rel, header, rows, findings)
        if len(header) == 2:
            keys = [row[0] for row in rows if len(row) >= 2]
            if '演练目标' in keys:
                for field in DRILL_FIELDS:
                    if field not in keys:
                        findings.append(('D01_DRILL_FIELDS', rel, '演练记录缺少字段: %s' % field))


def check_datetime(root, path, text, findings):
    rel = rel_path(root, path)
    for lineno, line in enumerate(text.splitlines(), 1):
        if '```' in line:
            continue
        if DATE_BAD.search(line):
            findings.append(('DT01_BAD_DATE', rel, '第 %d 行日期不是 YYYY-MM-DD: %s' % (lineno, line.strip()[:60])))
        if TIME_RE.search(line):
            if not TZ_RE.search(line):
                findings.append(('DT02_TIME_NO_TZ', rel, '第 %d 行时间未注明时区: %s' % (lineno, line.strip()[:60])))
            if re.search(r'(上午|下午)', line) or re.search(r'(AM|PM)\b', line):
                findings.append(('DT03_TIME_12H', rel, '第 %d 行时间不是 24 小时制: %s' % (lineno, line.strip()[:60])))


def iterate_text_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.lower().endswith(TEXT_EXT) or name in ('.gitignore',):
                yield os.path.join(dirpath, name)


def check_sensitive(root, repo_root, findings):
    for path in iterate_text_files(repo_root):
        rel = rel_path(repo_root, path)
        try:
            text = read_text(path)
        except OSError:
            continue
        emails = EMAIL_RE.findall(text)
        if emails:
            findings.append(('P01_EMAIL', rel, '出现邮箱样式的字符串: %s' % emails[0]))
        phones = PHONE_RE.findall(text)
        if phones:
            findings.append(('P02_PHONE', rel, '出现电话样式的字符串: %s' % str(phones[0])[:12]))
        if ID_RE.search(text):
            findings.append(('P03_ID_LIKE', rel, '出现证件号样式字符串'))
        if LOCAL_RE.search(text):
            findings.append(('H01_LOCAL_ADDRESS', rel, '出现本机地址字符串'))
        ip = IPV4_RE.search(text)
        if ip:
            findings.append(('H01_LOCAL_ADDRESS', rel, '出现点分四段地址: %s' % ip.group(0)))
        if SECRET_RE.search(text):
            findings.append(('H02_SECRET_TOKEN', rel, '出现密钥或鉴权头样式字符串'))
        if ABS_PATH_RE.search(text):
            findings.append(('H03_WINDOWS_ABS_PATH', rel, '出现盘符绝对路径'))
        if SHA40_RE.search(text):
            findings.append(('H04_LONG_SHA', rel, '出现 40 位十六进制串'))


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(root, export_dir, findings):
    target = os.path.join(export_dir, MANIFEST_NAME)
    rel = rel_path(root, target)
    if not os.path.isfile(target):
        findings.append(('E01_EXPORT_MANIFEST_MISSING', rel, '缺少导出哈希清单 %s' % MANIFEST_NAME))
        return None
    try:
        data = json.loads(read_text(target))
        entries = data.get('files')
        if not isinstance(entries, list) or not entries:
            raise ValueError('files 必须是非空数组')
        manifest = {}
        for item in entries:
            name = str(item['path']).replace('\\', '/')
            size = int(item['size'])
            digest = str(item['sha256']).strip().lower()
            if size <= 0:
                raise ValueError('字节数必须为正: %s' % name)
            if not SHA256_RE.match(digest):
                raise ValueError('sha256 必须是 64 位小写十六进制: %s' % name)
            if name in manifest:
                raise ValueError('清单条目重复: %s' % name)
            manifest[name] = (size, digest)
        return manifest
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        findings.append(('E01_EXPORT_MANIFEST_MISSING', rel, '清单无法解析: %s' % error))
        return None


def check_exports(root, findings):
    template_dir = os.path.join(root, '00-总览', TEMPLATE_DIR)
    export_dir = os.path.join(root, '00-总览', 'exports')
    prefix = '00-总览/exports/'
    expected = []
    for number in TEMPLATE_NUMBERS:
        hits = []
        if os.path.isdir(template_dir):
            for name in sorted(os.listdir(template_dir)):
                match = NAME_RE.match(name)
                if match and match.group(2) == number:
                    hits.append(name)
        if not hits:
            findings.append(('E01_EXPORT_MISSING', rel_path(root, template_dir), '缺少模板 %s' % number))
            continue
        stem = os.path.splitext(hits[0])[0]
        for ext in ('.docx', '.pdf'):
            name = stem + ext
            expected.append(prefix + name)
            target = os.path.join(export_dir, name)
            rel = rel_path(root, target)
            if not os.path.isfile(target):
                findings.append(('E01_EXPORT_MISSING', rel, '缺少导出产物 %s' % ext))
                continue
            size = os.path.getsize(target)
            if size < 3000:
                findings.append(('E02_EXPORT_BAD_MAGIC', rel, '导出产物过小: %d 字节' % size))
                continue
            with open(target, 'rb') as handle:
                head = handle.read(4)
            if ext == '.pdf' and not head.startswith(b'%PDF'):
                findings.append(('E02_EXPORT_BAD_MAGIC', rel, '不是有效 PDF 文件头'))
            if ext == '.docx' and not head.startswith(b'PK'):
                findings.append(('E02_EXPORT_BAD_MAGIC', rel, '不是有效 DOCX 包'))
    manifest = load_manifest(root, export_dir, findings)
    if manifest is None:
        return
    wanted = set(expected)
    for key in expected:
        rel = key
        if key not in manifest:
            findings.append(('E01_EXPORT_MANIFEST_MISSING', rel, '清单缺少条目'))
            continue
        target = os.path.join(root, key.replace('/', os.sep))
        if not os.path.isfile(target):
            continue
        want_size, want_digest = manifest[key]
        real_size = os.path.getsize(target)
        if real_size != want_size:
            findings.append(('E02_EXPORT_SIZE_MISMATCH', rel,
                             '清单字节数 %d 与实际 %d 不符' % (want_size, real_size)))
        real_digest = sha256_file(target)
        if real_digest != want_digest:
            findings.append(('E03_EXPORT_HASH_MISMATCH', rel,
                             '清单 sha256 %s… 与实际 %s… 不符' % (want_digest[:16], real_digest[:16])))
    for key in sorted(manifest):
        if key not in wanted:
            findings.append(('E01_EXPORT_MANIFEST_MISSING', key, '清单多出未入库产物条目'))

def validate(root, repo_root=None, check_export=False, hygiene=True):
    root = os.path.abspath(root)
    findings = []
    if not os.path.isdir(root):
        return [('S00_ROOT_MISSING', show_path(root), 'ops 目录不存在')]
    if repo_root is None:
        repo_root = os.path.dirname(os.path.dirname(root))
    present = sorted(name for name in os.listdir(root) if os.path.isdir(os.path.join(root, name)))
    for name in OPS_DIRS:
        if name not in present:
            findings.append(('S01_DIR_MISSING', name, '缺少子目录'))
    for name in present:
        if name not in OPS_DIRS:
            findings.append(('S01_DIR_EXTRA', name, '多出未约定的子目录'))
    readme = os.path.join(root, 'README.md')
    if not os.path.isfile(readme):
        findings.append(('S02_README_MISSING', 'README.md', 'docs/ops 根 README 缺失'))
    for name in OPS_DIRS:
        target = os.path.join(root, name, 'README.md')
        if not os.path.isfile(target):
            findings.append(('S02_README_MISSING', name + '/README.md', '子目录 README 缺失'))
            continue
        content = read_text(target)
        if '用途' not in content or len(content.strip()) < 120:
            findings.append(('S02_README_NO_PURPOSE', name + '/README.md', 'README 未说明用途或内容过短'))
    numbers = {}
    names = {}
    for path in md_files(root):
        name = os.path.basename(path)
        rel = rel_path(root, path)
        if name == 'README.md':
            continue
        names.setdefault(name, []).append(rel)
        match = NAME_RE.match(name)
        if not match:
            findings.append(('N01_BAD_NAME', rel, '文件名不符合 <编号>-<主题>-v<主>.<次>.md（编号可带 OPS- 前缀）'))
            continue
        number = match.group(2)
        numbers.setdefault(number, []).append(rel)
        parts = rel.split('/')
        top = parts[0]
        if len(parts) > 2 and parts[1] == TEMPLATE_DIR:
            if not number.startswith('9'):
                findings.append(('N02_NUMBER_SEGMENT', rel, '模板目录内编号必须以 9 开头: %s' % number))
        elif top in SEGMENT:
            if number[0] != SEGMENT[top]:
                findings.append(('N02_NUMBER_SEGMENT', rel,
                                 '编号 %s 与子目录 %s 的区段不一致' % (number, top)))
        text = read_text(path)
        tbls = tables(text)
        check_doc_headers(root, path, text, tbls, findings)
        check_templates(root, path, text, tbls, findings)
        check_all_tables(root, path, tbls, findings)
        check_datetime(root, path, text, findings)
    for number, paths in sorted(numbers.items()):
        if len(paths) > 1:
            findings.append(('N03_DUP_DOC_NO', paths[1], '文档编号 %s 重复: %s' % (number, ', '.join(paths))))
    for name, paths in sorted(names.items()):
        if len(paths) > 1:
            findings.append(('N04_DUP_FILENAME', paths[1], '文件名重复: %s' % name))
    if hygiene:
        check_sensitive(root, repo_root, findings)
    if check_export:
        check_exports(root, findings)
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description='validate docs/ops structure, naming, templates, dates and hygiene')
    ap.add_argument('--root')
    ap.add_argument('--repo-root', dest='repo_root')
    ap.add_argument('--check-exports', dest='check_exports', action='store_true')
    ap.add_argument('--no-hygiene', dest='hygiene', action='store_false')
    ap.add_argument('--log')
    ap.add_argument('--json', dest='json_path')
    args = ap.parse_args(argv)
    here = os.path.dirname(os.path.abspath(__file__))
    ops_root = args.root or os.path.dirname(here)
    repo_root = args.repo_root or os.path.dirname(os.path.dirname(os.path.abspath(ops_root)))
    findings = validate(ops_root, repo_root=repo_root, check_export=args.check_exports, hygiene=args.hygiene)
    lines = ['VALIDATE root=%s repo=%s exports=%s' % (show_path(ops_root), show_path(repo_root), args.check_exports)]
    for code, path, detail in findings:
        lines.append('FAIL %-26s %-58s :: %s' % (code, path, detail))
    counts = {}
    for code, _path, _detail in findings:
        counts[code] = counts.get(code, 0) + 1
    if counts:
        lines.append('CODES ' + ', '.join('%s=%d' % (k, counts[k]) for k in sorted(counts)))
    lines.append('RESULT %s findings=%d' % ('PASS' if not findings else 'FAIL', len(findings)))
    for line in lines:
        print(line)
    if args.log:
        parent = os.path.dirname(os.path.abspath(args.log))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        write_text(args.log, '\n'.join(lines) + '\n')
    if args.json_path:
        payload = [{'code': c, 'path': p, 'detail': d} for c, p, d in findings]
        write_text(args.json_path, json.dumps(payload, ensure_ascii=False, indent=2) + '\n')
    return 0 if not findings else 1


if __name__ == '__main__':
    sys.exit(main())
