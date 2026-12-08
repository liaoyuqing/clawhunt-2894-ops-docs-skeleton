#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性检查：同一输入连续导出两遍，逐份比对字节；可选核对仓库内已提交产物。

用法:
  python docs/ops/scripts/check_determinism.py
  python docs/ops/scripts/check_determinism.py --no-committed
  python docs/ops/scripts/check_determinism.py --read-only
  python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log

--read-only 不导出、不写任何产物，只校验仓库内六份产物的二进制结构：PDF 必须以
%PDF- 开头且 startxref 指向的偏移处是 xref；DOCX 必须是合法 zip，含
[Content_Types].xml 与 word/document.xml。二进制被换行符转换破坏时立刻失败。

判定: docx 与 pdf 两次导出的 sha256 必须逐一相等；核对已提交产物时还要求字节一致。
任一份不一致即 determinism=FAIL（只读模式为 determinism=READONLY-FAIL）并返回 1。
"""
import argparse
import hashlib
import os
import re
import shutil
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

import export_docs

TEMPLATES = ('9001', '9002', '9003')
FORMATS = ('docx', 'pdf')


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def exports_dir():
    return os.path.join(export_docs.OPS_ROOT, '00-总览', 'exports')


def artifacts():
    """返回 [(格式, 文件名, 仓库内产物路径)]，顺序固定为 9001/9002/9003 x docx/pdf。"""
    rows = []
    for template_id in TEMPLATES:
        src = export_docs.resolve_template(template_id)
        stem = os.path.splitext(os.path.basename(src))[0]
        for fmt in FORMATS:
            rows.append((fmt, stem + '.' + fmt, os.path.join(exports_dir(), stem + '.' + fmt)))
    return rows


def structure_problems(path, fmt):
    """校验二进制结构，返回问题列表；空列表表示合法。任何异常都算结构问题。"""
    try:
        return _structure_problems(path, fmt)
    except Exception as error:
        return ['结构校验异常: %s' % error]


def _structure_problems(path, fmt):
    problems = []
    if fmt == 'pdf':
        with open(path, 'rb') as handle:
            data = handle.read()
        if not data.startswith(b'%PDF-'):
            problems.append('缺少 %PDF- 文件头')
        if not data.rstrip().endswith(b'%%EOF'):
            problems.append('缺少 %%EOF 结尾')
        pos = data.rfind(b'startxref')
        if pos < 0:
            problems.append('缺少 startxref')
        else:
            match = re.search(rb'startxref\s+(\d+)', data[pos:])
            if not match:
                problems.append('startxref 数值不可读')
            else:
                offset = int(match.group(1))
                target = data[offset:offset + 16].lstrip(b'\r\n\t ')
                if offset <= 0 or offset >= len(data):
                    problems.append('startxref 偏移越界: %d' % offset)
                elif not target.startswith(b'xref'):
                    problems.append('startxref 偏移 %d 处不是 xref' % offset)
    else:
        if not zipfile.is_zipfile(path):
            problems.append('不是合法 zip')
        else:
            with zipfile.ZipFile(path) as archive:
                if archive.testzip() is not None:
                    problems.append('zip 条目损坏')
                names = set(archive.namelist())
                for required in ('[Content_Types].xml', 'word/document.xml'):
                    if required not in names:
                        problems.append('缺少 %s' % required)
    return problems


def export_to(out_dir):
    """把三份模板导出到 out_dir，返回 {文件名: 绝对路径}。"""
    os.makedirs(out_dir, exist_ok=True)
    produced = {}
    for template_id in TEMPLATES:
        src = export_docs.resolve_template(template_id)
        with open(src, 'r', encoding='utf-8') as handle:
            blocks = export_docs.mdparse.parse(handle.read())
        title = export_docs.title_of(blocks)
        stem = os.path.splitext(os.path.basename(src))[0]
        for fmt in FORMATS:
            target = os.path.join(out_dir, stem + '.' + fmt)
            if fmt == 'docx':
                export_docs.export_docx(blocks, target, title)
            else:
                export_docs.export_pdf(blocks, target, title)
            produced[os.path.basename(target)] = target
    return produced


def rel(path, root):
    try:
        return os.path.relpath(path, root).replace(os.sep, '/')
    except ValueError:
        return os.path.basename(path)


def emit(lines, log_path):
    for line in lines:
        print(line)
    if log_path:
        parent = os.path.dirname(os.path.abspath(log_path))
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        with open(log_path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write('\n'.join(lines) + '\n')


def run_read_only(log_path):
    root = export_docs.REPO_ROOT
    directory = exports_dir()
    lines = [
        'READONLY root=%s' % rel(root, root),
        'READONLY dir=%s' % rel(directory, root),
    ]
    bad = []
    checked = 0
    for fmt, name, path in artifacts():
        if not os.path.isfile(path):
            bad.append('missing ' + name)
            lines.append('READONLY ARTIFACT %-4s %-58s status=FAIL(missing)' % (fmt, name))
            continue
        checked += 1
        problems = structure_problems(path, fmt)
        size = os.path.getsize(path)
        digest = sha256_of(path)
        if problems:
            bad.append('%s: %s' % (name, ', '.join(problems)))
            lines.append('READONLY ARTIFACT %-4s %-58s size=%-6d sha256=%s status=FAIL(%s)'
                         % (fmt, name, size, digest, ', '.join(problems)))
        else:
            lines.append('READONLY ARTIFACT %-4s %-58s size=%-6d sha256=%s status=PASS'
                         % (fmt, name, size, digest))
    if bad:
        lines.append('READONLY CHECK FAIL %d 份结构不合法' % len(bad))
        for item in bad:
            lines.append('  ' + item)
    else:
        lines.append('READONLY CHECK PASS %d 份二进制结构合法（PDF xref 偏移、DOCX zip）' % checked)
    lines.append('determinism=%s' % ('READONLY-FAIL' if bad else 'READONLY-PASS'))
    emit(lines, log_path)
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description='check byte level determinism of docx and pdf exports')
    ap.add_argument('--log')
    ap.add_argument('--no-committed', dest='committed', action='store_false')
    ap.add_argument('--read-only', dest='read_only', action='store_true')
    ap.add_argument('--keep', action='store_true')
    ap.add_argument('--workdir')
    args = ap.parse_args(argv)

    if args.read_only:
        return run_read_only(args.log)

    root = export_docs.REPO_ROOT
    base = args.workdir or tempfile.mkdtemp(prefix='ops-det-')
    run1 = os.path.join(base, 'run1')
    run2 = os.path.join(base, 'run2')
    lines = [
        'DETERMINISM root=%s' % rel(root, root),
        'RUN1 %s' % rel(run1, root),
        'RUN2 %s' % rel(run2, root),
    ]
    failed = []
    stats = {}
    try:
        first = export_to(run1)
        second = export_to(run2)
        for name in sorted(first):
            one = sha256_of(first[name])
            two = sha256_of(second[name])
            size = os.path.getsize(first[name])
            stats[name] = one
            fmt = name.rsplit('.', 1)[-1]
            lines.append('ARTIFACT %-4s %-58s size=%-6d sha256=%s' % (fmt, name, size, one))
            if one != two:
                failed.append('%s sha256 %s != %s' % (name, one[:16], two[:16]))

        docx_bad = [item for item in failed if item.endswith('.docx') or '.docx ' in item]
        pdf_bad = [item for item in failed if item.endswith('.pdf') or '.pdf ' in item]
        lines.append('CHECK docx-bytes=%s pdf-bytes=%s'
                     % ('FAIL' if docx_bad else 'PASS', 'FAIL' if pdf_bad else 'PASS'))

        if args.committed:
            directory = exports_dir()
            mismatches = []
            checked = 0
            if os.path.isdir(directory):
                for name in sorted(stats):
                    target = os.path.join(directory, name)
                    if not os.path.isfile(target):
                        mismatches.append('missing ' + name)
                        continue
                    checked += 1
                    problems = structure_problems(target, name.rsplit('.', 1)[-1])
                    if problems:
                        mismatches.append('broken %s (%s)' % (name, ', '.join(problems)))
                    elif sha256_of(target) != stats[name]:
                        mismatches.append('stale ' + name)
            if checked == 0 and not mismatches:
                lines.append('COMMITTED SKIP 目录为空: %s' % rel(directory, root))
            elif mismatches:
                failed.extend(mismatches)
                lines.append('COMMITTED FAIL %s' % ', '.join(mismatches))
            else:
                lines.append('COMMITTED PASS %d 份与重新导出的一致' % checked)
        else:
            lines.append('COMMITTED SKIP --no-committed')
    finally:
        if not args.keep:
            shutil.rmtree(base, ignore_errors=True)
        else:
            lines.append('KEEP %s' % base)

    lines.append('determinism=%s' % ('FAIL' if failed else 'PASS'))
    emit(lines, args.log)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
