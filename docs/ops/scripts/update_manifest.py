#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重新生成导出产物哈希清单 docs/ops/00-总览/exports/SHA256SUMS.json。

用法:
  python docs/ops/scripts/update_manifest.py
  python docs/ops/scripts/update_manifest.py --check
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

HERE = os.path.dirname(os.path.abspath(__file__))
OPS_ROOT = os.path.dirname(HERE)
EXPORT_DIR = os.path.join(OPS_ROOT, '00-总览', 'exports')
MANIFEST = os.path.join(EXPORT_DIR, 'SHA256SUMS.json')
NAME_RE = re.compile(r'^(OPS-)?([0-9]{4})-(.+)-v([0-9]+)\.([0-9]+)\.(docx|pdf)$')


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(65536), b''):
            digest.update(chunk)
    return digest.hexdigest()


def collect():
    files = []
    for name in sorted(os.listdir(EXPORT_DIR)):
        if not NAME_RE.match(name):
            continue
        target = os.path.join(EXPORT_DIR, name)
        files.append({'path': '00-总览/exports/' + name,
                      'size': os.path.getsize(target),
                      'sha256': sha256_file(target)})
    return files


def render(files):
    body = ',\n'.join('    ' + json.dumps(item, ensure_ascii=False) for item in files)
    return '{\n  "algorithm": "sha256",\n  "files": [\n' + body + '\n  ]\n}\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description='rebuild or check the export hash manifest')
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args(argv)
    files = collect()
    text = render(files)
    if args.check:
        current = ''
        if os.path.isfile(MANIFEST):
            with open(MANIFEST, 'r', encoding='utf-8') as handle:
                current = handle.read()
        same = current == text
        print('MANIFEST entries=%d %s' % (len(files), 'MATCH' if same else 'STALE'))
        return 0 if same else 1
    with open(MANIFEST, 'w', encoding='utf-8', newline='\n') as handle:
        handle.write(text)
    print('MANIFEST written=%s entries=%d' % (os.path.basename(MANIFEST), len(files)))
    for item in files:
        print('  %s %d %s' % (item['path'], item['size'], item['sha256'][:16]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
