#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""负向用例自测：在临时副本上逐条改坏文档库，断言校验器必须变红。

用法:
  python docs/ops/scripts/selftest_negative.py
  python docs/ops/scripts/selftest_negative.py --log docs/checks/negatives.log
  python docs/ops/scripts/selftest_negative.py --keep
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys
import subprocess
import tempfile

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from validate_ops_docs import (  # noqa: E402
    NAME_RE, OPS_DIRS, TEMPLATE_DIR, read_text, split_row, validate, write_text,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def ops_dir(root):
    return os.path.join(root, 'docs', 'ops')


def doc(root, sub, number):
    pattern = os.path.join(ops_dir(root), sub, number + '-*.md')
    hits = sorted(glob.glob(pattern))
    if not hits:
        raise AssertionError('fixture missing: %s/%s' % (sub, number))
    return hits[0]


def edit(path, old, new):
    text = read_text(path)
    if old not in text:
        raise AssertionError('mutation anchor missing in %s: %s' % (os.path.basename(path), old))
    write_text(path, text.replace(old, new, 1))


def append(path, extra):
    write_text(path, read_text(path) + extra)


def table_blocks(text):
    """返回 [(起始行, 结束行, 行列表)]，仅包含管道表格。"""
    lines = text.splitlines()
    blocks = []
    index = 0
    while index < len(lines):
        if lines[index].strip().startswith('|'):
            start = index
            while index < len(lines) and lines[index].strip().startswith('|'):
                index += 1
            blocks.append((start, index, lines[start:index]))
            continue
        index += 1
    return lines, blocks


def drop_column(path, keyword, column):
    text = read_text(path)
    lines, blocks = table_blocks(text)
    changed = False
    for start, end, block in reversed(blocks):
        header = split_row(block[0])
        if keyword not in header or column not in header:
            continue
        idx = header.index(column)
        rebuilt = []
        for line in block:
            cells = split_row(line)
            cells = cells[:idx] + cells[idx + 1:]
            rebuilt.append('| ' + ' | '.join(cells) + ' |')
        lines[start:end] = rebuilt
        changed = True
    if not changed:
        raise AssertionError('column %s not found under %s in %s' % (column, keyword, os.path.basename(path)))
    write_text(path, '\n'.join(lines) + '\n')


def drop_row(path, label):
    text = read_text(path)
    out = [line for line in text.splitlines() if not line.strip().startswith('| ' + label + ' |')]
    if len(out) == len(text.splitlines()):
        raise AssertionError('row %s not found in %s' % (label, os.path.basename(path)))
    write_text(path, '\n'.join(out) + '\n')


def set_header(path, field, value):
    text = read_text(path)
    pattern = re.compile(r'^\| ' + field + r' \|[^|]*\|$', re.MULTILINE)
    if not pattern.search(text):
        raise AssertionError('header field %s not found in %s' % (field, os.path.basename(path)))
    write_text(path, pattern.sub('| ' + field + ' | ' + value + ' |', text, count=1))


def drop_section(path, title):
    text = read_text(path)
    pattern = re.compile(r'^## ' + title + r'\s*$', re.MULTILINE)
    match = pattern.search(text)
    if not match:
        raise AssertionError('section %s not found in %s' % (title, os.path.basename(path)))
    start = match.start()
    rest = text[start:].splitlines(keepends=True)
    keep = [rest[0]]
    for line in rest[1:]:
        if line.startswith('## '):
            break
        keep.append(line)
    write_text(path, text[:start] + text[start + len(''.join(keep)):])


# 负向用例：每条只破一处，期望至少命中一个指定错误码。
def case_dir_missing(root):
    shutil.rmtree(os.path.join(ops_dir(root), '10-试运行'))


def case_dir_extra(root):
    os.makedirs(os.path.join(ops_dir(root), '80-杂项'))


def case_readme_missing(root):
    os.remove(os.path.join(ops_dir(root), '30-回滚', 'README.md'))


def case_readme_vague(root):
    write_text(os.path.join(ops_dir(root), '40-值守', 'README.md'), '占位。\n')


def case_bad_name(root):
    src = doc(root, '10-试运行', 'OPS-1001')
    os.rename(src, os.path.join(os.path.dirname(src), '1001-试运行计划_v1.md'))


def case_no_topic(root):
    src = doc(root, '10-试运行', 'OPS-1001')
    os.rename(src, os.path.join(os.path.dirname(src), '1001-v1.0.md'))


def case_no_version(root):
    src = doc(root, '10-试运行', 'OPS-1001')
    os.rename(src, os.path.join(os.path.dirname(src), '1001-试运行计划.md'))


# 正向用例：买方字面形态（纯数字编号）必须零 finding。
def ok_plain_number(root):
    src = doc(root, '10-试运行', 'OPS-1001')
    os.rename(src, os.path.join(os.path.dirname(src), '1001-试运行计划-v1.0.md'))


def ok_plain_template(root):
    src = doc(root, os.path.join('00-总览', TEMPLATE_DIR), 'OPS-9001')
    new_stem = '9001-通用文档模板-v1.0'
    os.rename(src, os.path.join(os.path.dirname(src), new_stem + '.md'))
    export_dir = os.path.join(ops_dir(root), '00-总览', 'exports')
    for ext in ('.docx', '.pdf'):
        old = os.path.join(export_dir, 'OPS-9001-通用文档模板-v1.0' + ext)
        if os.path.isfile(old):
            os.rename(old, os.path.join(export_dir, new_stem + ext))
    rename_manifest(root, 'OPS-9001-通用文档模板-v1.0', new_stem)


def case_wrong_segment(root):
    src = doc(root, '60-应急预案', 'OPS-6001')
    shutil.copyfile(src, os.path.join(os.path.dirname(src), 'OPS-1009-编号跑出区段-v1.0.md'))


def case_dup_number(root):
    src = doc(root, '10-试运行', 'OPS-1001')
    shutil.copyfile(src, os.path.join(os.path.dirname(src), 'OPS-1001-第二份-v1.0.md'))


def case_dup_filename(root):
    src = doc(root, '50-运维手册', 'OPS-5001')
    shutil.copyfile(src, os.path.join(ops_dir(root), '40-值守', os.path.basename(src)))


def case_header_field(root):
    drop_row(doc(root, '50-运维手册', 'OPS-5001'), '负责角色')


def case_bad_status(root):
    set_header(doc(root, '50-运维手册', 'OPS-5001'), '状态', '已归档')


def case_bad_env(root):
    set_header(doc(root, '50-运维手册', 'OPS-5001'), '适用环境', '预发')


def case_no_revision(root):
    path = doc(root, '50-运维手册', 'OPS-5001')
    text = read_text(path)
    start = text.index('## 修订记录')
    end = text.index('## 适用范围')
    write_text(path, text[:start] + text[end:])


def case_revision_no_evidence(root):
    drop_column(doc(root, '50-运维手册', 'OPS-5001'), '修订说明', '证据链接')


def case_template_9001_evidence(root):
    drop_column(doc(root, os.path.join('00-总览', TEMPLATE_DIR), 'OPS-9001'), '修订说明', '证据链接')


def case_template_9002_evidence(root):
    drop_column(doc(root, os.path.join('00-总览', TEMPLATE_DIR), 'OPS-9002'), '修订说明', '证据链接')


def case_template_9003_evidence(root):
    drop_column(doc(root, os.path.join('00-总览', TEMPLATE_DIR), 'OPS-9003'), '修订说明', '证据链接')


def case_determinism_tamper(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports', 'OPS-9001-通用文档模板-v1.0.docx')
    with open(target, 'r+b') as handle:
        handle.seek(64)
        value = handle.read(1)
        handle.seek(64)
        handle.write(bytes([value[0] ^ 0x01]))


def determinism_check_fails(root):
    script = os.path.join(ops_dir(root), 'scripts', 'check_determinism.py')
    proc = subprocess.run([sys.executable, script], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding='utf-8')
    return proc.returncode != 0 and 'determinism=FAIL' in proc.stdout


def case_pdf_crlf(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports', 'OPS-9001-通用文档模板-v1.0.pdf')
    with open(target, 'rb') as handle:
        data = handle.read()
    with open(target, 'wb') as handle:
        handle.write(data.replace(b'\n', b'\r\n'))


def case_pdf_no_magic(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports', 'OPS-9003-演练记录模板-v1.0.pdf')
    with open(target, 'rb') as handle:
        data = handle.read()
    with open(target, 'wb') as handle:
        handle.write(b'X' + data[1:])


def case_docx_not_zip(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports', 'OPS-9002-检查表模板-v1.0.docx')
    with open(target, 'rb') as handle:
        data = handle.read()
    with open(target, 'wb') as handle:
        handle.write(b'not a zip archive' + data[:64])


def readonly_check_fails(root):
    script = os.path.join(ops_dir(root), 'scripts', 'check_determinism.py')
    proc = subprocess.run([sys.executable, script, '--read-only'], cwd=root, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, encoding='utf-8')
    return proc.returncode != 0 and 'determinism=READONLY-FAIL' in proc.stdout
def export_dir(root):
    return os.path.join(ops_dir(root), '00-总览', 'exports')


def manifest_file(root):
    return os.path.join(export_dir(root), 'SHA256SUMS.json')


def read_manifest(root):
    return json.loads(read_text(manifest_file(root)))


def write_manifest(root, data):
    write_text(manifest_file(root), json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def rename_manifest(root, old_stem, new_stem):
    data = read_manifest(root)
    prefix = '00-总览/exports/'
    for item in data['files']:
        if item['path'] == prefix + old_stem + '.docx':
            item['path'] = prefix + new_stem + '.docx'
        elif item['path'] == prefix + old_stem + '.pdf':
            item['path'] = prefix + new_stem + '.pdf'
    write_manifest(root, data)


def case_export_hash_tamper(root):
    target = os.path.join(export_dir(root), 'OPS-9001-通用文档模板-v1.0.pdf')
    with open(target, 'r+b') as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        handle.seek(size // 2)
        value = handle.read(1)
        handle.seek(size // 2)
        handle.write(bytes([value[0] ^ 0x01]))


def case_manifest_missing_entry(root):
    data = read_manifest(root)
    data['files'] = [item for item in data['files'] if 'OPS-9002' not in item['path']]
    write_manifest(root, data)


def case_manifest_zero_hash(root):
    data = read_manifest(root)
    data['files'][0]['sha256'] = '0' * 64
    write_manifest(root, data)


def case_manifest_size_tamper(root):
    data = read_manifest(root)
    data['files'][0]['size'] = int(data['files'][0]['size']) + 1
    write_manifest(root, data)

def case_version_mismatch(root):
    set_header(doc(root, '50-运维手册', 'OPS-5001'), '版本', 'v2.3')


def case_number_mismatch(root):
    set_header(doc(root, '20-上线与切换', 'OPS-2001'), '文档编号', 'OPS-2099')


def case_template_section(root):
    drop_section(doc(root, os.path.join('00-总览', TEMPLATE_DIR), 'OPS-9001'), '附录')


def case_check_columns(root):
    drop_column(doc(root, '10-试运行', 'OPS-1002'), '检查项', '判定方式')


def case_check_evidence(root):
    drop_column(doc(root, '10-试运行', 'OPS-1002'), '检查项', '证据链接')


def case_check_result(root):
    edit(doc(root, '10-试运行', 'OPS-1002'), '| 通过 |', '| 已通过 |')


def case_drill_field(root):
    drop_row(doc(root, '70-演练记录', 'OPS-7001'), '是否达标')


def case_email(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n联系人：' + 'ops' + chr(64) + 'example' + chr(46) + 'com\n')


def case_phone(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n热线：' + '138' + '0000' + '1234' + '\n')


def case_id_like(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n证件：' + '1101' + '0519' + '9001' + '0139' + '57' + '\n')


def case_local_ip(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n入口：' + '.'.join(['10', '20', '30', '40']) + '\n')


def case_secret(root):
    append(doc(root, '50-运维手册', 'OPS-5001'),
           '\n' + 'cph' + '_' + '9f3ab77c' + ' 与 ' + 'Bea' + 'rer ' + 'abcdef0123456789' + '\n')


def case_abs_path(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n脚本：' + 'C' + ':' + '\\' + 'temp\\check.ps1\n')


def case_long_sha(root):
    append(doc(root, '50-运维手册', 'OPS-5001'), '\n提交：' + 'a' * 40 + '\n')


def case_export_missing(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports')
    victims = sorted(glob.glob(os.path.join(target, 'OPS-9002-*.docx')))
    if not victims:
        raise AssertionError('fixture missing: exports/OPS-9002 docx')
    os.remove(victims[0])


def case_export_bad_magic(root):
    target = os.path.join(ops_dir(root), '00-总览', 'exports')
    victims = sorted(glob.glob(os.path.join(target, 'OPS-9003-*.pdf')))
    if not victims:
        raise AssertionError('fixture missing: exports/OPS-9003 pdf')
    with open(victims[0], 'wb') as handle:
        handle.write(b'not a pdf')


CASES = [
    ('纯数字编号符合买方字面形态', None, ok_plain_number, False, True),
    ('纯数字模板编号 9001 段', None, ok_plain_template, True, True),
    ('删除子目录 10-试运行', 'S01_DIR_MISSING', case_dir_missing, False, True),
    ('新增未约定子目录 80-杂项', 'S01_DIR_EXTRA', case_dir_extra, False, True),
    ('删除子目录 README', 'S02_README_MISSING', case_readme_missing, False, True),
    ('README 只写占位符', 'S02_README_NO_PURPOSE', case_readme_vague, False, True),
    ('文件名版本段写成下划线', 'N01_BAD_NAME', case_bad_name, False, True),
    ('文件名缺少主题段', 'N01_BAD_NAME', case_no_topic, False, True),
    ('文件名缺少版本段', 'N01_BAD_NAME', case_no_version, False, True),
    ('编号区段与目录不符', 'N02_NUMBER_SEGMENT', case_wrong_segment, False, True),
    ('同一编号出现两份', 'N03_DUP_DOC_NO', case_dup_number, False, True),
    ('不同目录出现同名文件', 'N04_DUP_FILENAME', case_dup_filename, False, True),
    ('文档头缺负责角色', 'T01_HEADER_MISSING_FIELD', case_header_field, False, True),
    ('状态写出枚举之外', 'T02_BAD_STATUS', case_bad_status, False, True),
    ('适用环境写出枚举之外', 'T03_BAD_ENV', case_bad_env, False, True),
    ('整张修订记录表被删除', 'T04_REVISION_TABLE', case_no_revision, False, True),
    ('修订记录缺证据链接列', 'T05_REV_EVIDENCE_COLUMN', case_revision_no_evidence, False, True),
    ('9001 模板缺证据链接列', 'T05_REV_EVIDENCE_COLUMN', case_template_9001_evidence, False, True),
    ('9002 模板缺证据链接列', 'T05_REV_EVIDENCE_COLUMN', case_template_9002_evidence, False, True),
    ('9003 模板缺证据链接列', 'T05_REV_EVIDENCE_COLUMN', case_template_9003_evidence, False, True),
    ('文档头版本与文件名不符', 'T06_VERSION_MISMATCH', case_version_mismatch, False, True),
    ('文档头编号与文件名不符', 'T07_NUMBER_MISMATCH', case_number_mismatch, False, True),
    ('模板缺附录章节', 'T08_MISSING_SECTION', case_template_section, False, True),
    ('检查表缺判定方式列', 'C01_CHECK_COLUMNS', case_check_columns, False, True),
    ('检查表缺证据链接列', 'C02_CHECK_EVIDENCE_COLUMN', case_check_evidence, False, True),
    ('检查结果写出枚举之外', 'C03_CHECK_RESULT_ENUM', case_check_result, False, True),
    ('演练记录缺是否达标', 'D01_DRILL_FIELDS', case_drill_field, False, True),
    ('正文出现邮箱', 'P01_EMAIL', case_email, False, True),
    ('正文出现手机号', 'P02_PHONE', case_phone, False, True),
    ('正文出现证件号', 'P03_ID_LIKE', case_id_like, False, True),
    ('正文出现内网地址', 'H01_LOCAL_ADDRESS', case_local_ip, False, True),
    ('正文出现密钥与鉴权头', 'H02_SECRET_TOKEN', case_secret, False, True),
    ('正文出现盘符路径', 'H03_WINDOWS_ABS_PATH', case_abs_path, False, True),
    ('正文出现 40 位提交号', 'H04_LONG_SHA', case_long_sha, False, True),
    ('导出产物缺失', 'E01_EXPORT_MISSING', case_export_missing, True, True),
    ('导出产物文件头损坏', 'E02_EXPORT_BAD_MAGIC', case_export_bad_magic, True, True),
    ('产物被改一字节后确定性检查必须红', 'DETERMINISM_FAIL', case_determinism_tamper, False, False),
    ('PDF 被换行符转换成 CRLF', 'READONLY_FAIL', case_pdf_crlf, False, False),
    ('PDF 文件头被改坏', 'READONLY_FAIL', case_pdf_no_magic, False, False),
    ('DOCX 不是合法 zip', 'READONLY_FAIL', case_docx_not_zip, False, False),
    ('已入库 PDF 被改一字节（结构仍合法）', 'E03_EXPORT_HASH_MISMATCH', case_export_hash_tamper, True, True),
    ('哈希清单删掉一条产物', 'E01_EXPORT_MANIFEST_MISSING', case_manifest_missing_entry, True, True),
    ('哈希清单 sha256 改为全 0', 'E03_EXPORT_HASH_MISMATCH', case_manifest_zero_hash, True, True),
    ('哈希清单字节数被改', 'E02_EXPORT_SIZE_MISMATCH', case_manifest_size_tamper, True, True),
]


def run_case(root, index, mutate, expected, check_export, hygiene):
    if expected == 'DETERMINISM_FAIL':
        return [], determinism_check_fails(root)
    if expected == 'READONLY_FAIL':
        return [], readonly_check_fails(root)
    findings = validate(ops_dir(root), repo_root=root, check_export=check_export, hygiene=hygiene)
    codes = [item[0] for item in findings]
    if expected is None:
        return codes, not codes
    return codes, expected in codes


def main(argv=None):
    ap = argparse.ArgumentParser(description='negative self test for validate_ops_docs.py')
    ap.add_argument('--log')
    ap.add_argument('--keep', action='store_true')
    args = ap.parse_args(argv)
    baseline = validate(ops_dir(REPO_ROOT), repo_root=REPO_ROOT, check_export=True, hygiene=True)
    lines = []
    if baseline:
        lines.append('BASELINE FAIL findings=%d' % len(baseline))
        for code, path, detail in baseline:
            lines.append('  %s %s :: %s' % (code, path, detail))
    else:
        lines.append('BASELINE PASS findings=0')
    workspace = tempfile.mkdtemp(prefix='opsneg-')
    passed = 0
    failed = 0
    try:
        for index, (label, expected, mutate, check_export, hygiene) in enumerate(CASES, 1):
            root = os.path.join(workspace, 'case%02d' % index)
            shutil.copytree(REPO_ROOT, root, ignore=shutil.ignore_patterns('.git', '__pycache__'))
            try:
                mutate(root)
            except AssertionError as error:
                failed += 1
                lines.append('CASE %02d FAIL %-34s fixture: %s' % (index, label, error))
                continue
            codes, hit = run_case(root, index, mutate, expected, check_export, hygiene)
            if hit:
                passed += 1
                lines.append('CASE %02d PASS %-34s expect=%-24s findings=%d' % (index, label, expected or 'no findings', len(codes)))
            else:
                failed += 1
                lines.append('CASE %02d FAIL %-34s expect=%-24s got=%s' % (index, label, expected or 'no findings', ','.join(sorted(set(codes))) or 'none'))
            if not args.keep:
                shutil.rmtree(root, ignore_errors=True)
    finally:
        if args.keep:
            lines.append('KEEP %s' % workspace)
        elif os.path.isdir(workspace):
            shutil.rmtree(workspace, ignore_errors=True)
    lines.append('SUMMARY cases=%d passed=%d failed=%d exit=%d' % (len(CASES), passed, failed, 0 if failed == 0 and not baseline else 1))
    for line in lines:
        print(line)
    if args.log:
        parent = os.path.dirname(os.path.abspath(args.log))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        write_text(args.log, '\n'.join(lines) + '\n')
    return 0 if failed == 0 and not baseline else 1


if __name__ == '__main__':
    sys.exit(main())
