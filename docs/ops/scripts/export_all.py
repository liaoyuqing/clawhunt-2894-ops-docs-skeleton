#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 docs/ops 的三份模板一次性导出为 Word 与 PDF，并输出可核对的清单。

用法:
  python docs/ops/scripts/export_all.py
  python docs/ops/scripts/export_all.py --log docs/checks/export.log
"""
import argparse
import os
import sys

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

import export_docs

TEMPLATES = ('9001', '9002', '9003')


def main(argv=None):
    ap = argparse.ArgumentParser(description='export all templates to docx and pdf')
    ap.add_argument('--log')
    ap.add_argument('--out-dir', dest='out_dir')
    args = ap.parse_args(argv)
    lines = []
    rc = 0
    for template_id in TEMPLATES:
        src = export_docs.resolve_template(template_id)
        blocks = export_docs.mdparse.parse(open(src, 'r', encoding='utf-8').read())
        title = export_docs.title_of(blocks)
        out_dir = args.out_dir or os.path.join(export_docs.OPS_ROOT, '00-总览', 'exports')
        os.makedirs(out_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(src))[0]
        rel_src = os.path.relpath(src, export_docs.REPO_ROOT).replace(os.sep, '/')
        for fmt in ('docx', 'pdf'):
            target = os.path.join(out_dir, stem + '.' + fmt)
            try:
                if fmt == 'docx':
                    export_docs.export_docx(blocks, target, title)
                else:
                    export_docs.export_pdf(blocks, target, title)
                rel_out = os.path.relpath(target, export_docs.REPO_ROOT).replace(os.sep, '/')
                lines.append('EXPORT OK   %-4s %-62s %7d bytes  <- %s'
                             % (fmt, rel_out, os.path.getsize(target), rel_src))
            except Exception as exc:  # noqa: BLE001
                rc = 1
                lines.append('EXPORT FAIL %-4s %s: %s' % (fmt, stem, exc))
    lines.append('SUMMARY templates=%d exports=%d exit=%d'
                 % (len(TEMPLATES), sum(1 for x in lines if x.startswith('EXPORT OK')), rc))
    for line in lines:
        print(line)
    if args.log:
        with open(args.log, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write('\n'.join(lines) + '\n')
    return rc


if __name__ == '__main__':
    sys.exit(main())
