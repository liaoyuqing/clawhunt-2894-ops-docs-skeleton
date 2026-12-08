#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""确定性检查：同一输入连续导出两遍，逐份比对字节；可选核对仓库内已提交产物。

用法:
  python docs/ops/scripts/check_determinism.py
  python docs/ops/scripts/check_determinism.py --no-committed
  python docs/ops/scripts/check_determinism.py --log docs/checks/determinism.log

判定: docx 与 pdf 两次导出的 sha256 必须逐一相等；--committed 时还要求与已提交产物一致。
任一份不一致即 determinism=FAIL 并返回 1。
"""
import argparse
import hashlib
import os
import shutil
import sys
import tempfile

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


def main(argv=None):
    ap = argparse.ArgumentParser(description='check byte level determinism of docx and pdf exports')
    ap.add_argument('--log')
    ap.add_argument('--no-committed', dest='committed', action='store_false')
    ap.add_argument('--keep', action='store_true')
    ap.add_argument('--workdir')
    args = ap.parse_args(argv)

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
            exports_dir = os.path.join(export_docs.OPS_ROOT, '00-总览', 'exports')
            mismatches = []
            checked = 0
            if os.path.isdir(exports_dir):
                for name in sorted(stats):
                    target = os.path.join(exports_dir, name)
                    if not os.path.isfile(target):
                        mismatches.append('missing ' + name)
                        continue
                    checked += 1
                    if sha256_of(target) != stats[name]:
                        mismatches.append('stale ' + name)
            if checked == 0 and not mismatches:
                lines.append('COMMITTED SKIP 目录为空: %s' % rel(exports_dir, root))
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
    for line in lines:
        print(line)
    if args.log:
        log_dir = os.path.dirname(os.path.abspath(args.log))
        if log_dir and not os.path.isdir(log_dir):
            os.makedirs(log_dir)
        with open(args.log, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write('\n'.join(lines) + '\n')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
