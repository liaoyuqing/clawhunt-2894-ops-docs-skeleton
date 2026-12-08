#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简 Markdown 解析：把标题、段落、列表、代码块、表格、引用解析成块列表。

只覆盖文档库实际用到的语法，保证 docx / pdf 两种导出共用同一份解析结果。
"""
import re

INLINE = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
UL = re.compile(r"^(\s*)[-*+]\s+(.*)$")
OL = re.compile(r"^(\s*)(\d+[.)])\s+(.*)$")


def split_row(line):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]


def is_sep(line):
    cells = split_row(line)
    return bool(cells) and all(re.fullmatch(r':?-{2,}:?', c) for c in cells)


def parse(text):
    lines = text.splitlines()
    blocks = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        s = raw.strip()
        if not s:
            i += 1
            continue
        if s.startswith('```'):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith('```'):
                buf.append(lines[i])
                i += 1
            i += 1
            blocks.append({'kind': 'code', 'text': '\n'.join(buf)})
            continue
        m = HEADING.match(s)
        if m:
            blocks.append({'kind': 'heading', 'level': len(m.group(1)), 'text': m.group(2).strip()})
            i += 1
            continue
        if s.startswith('|'):
            buf = []
            while i < n and lines[i].strip().startswith('|'):
                buf.append(lines[i])
                i += 1
            if len(buf) >= 2 and is_sep(buf[1]):
                header = split_row(buf[0])
                rows = [split_row(b) for b in buf[2:] if b.strip()]
                blocks.append({'kind': 'table', 'header': header, 'rows': rows})
            else:
                for b in buf:
                    blocks.append({'kind': 'para', 'text': b.strip()})
            continue
        if s in ('---', '***', '___'):
            blocks.append({'kind': 'hr'})
            i += 1
            continue
        m = UL.match(raw)
        if m:
            blocks.append({'kind': 'list', 'ordered': False, 'level': len(m.group(1)) // 2, 'text': m.group(2).strip()})
            i += 1
            continue
        m = OL.match(raw)
        if m:
            blocks.append({'kind': 'list', 'ordered': True, 'level': len(m.group(1)) // 2, 'text': m.group(3).strip()})
            i += 1
            continue
        if s.startswith('>'):
            buf = []
            while i < n and lines[i].strip().startswith('>'):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append({'kind': 'quote', 'text': ' '.join(x for x in buf if x)})
            continue
        blocks.append({'kind': 'para', 'text': s})
        i += 1
    return blocks


def inline_runs(text):
    runs = []
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith('**') and part.endswith('**') and len(part) > 4:
            runs.append((part[2:-2], 'bold'))
        elif part.startswith('`') and part.endswith('`') and len(part) > 2:
            runs.append((part[1:-1], 'code'))
        elif part.startswith('*') and part.endswith('*') and len(part) > 2:
            runs.append((part[1:-1], 'italic'))
        else:
            runs.append((part, 'text'))
    return runs


def to_markup(text):
    out = []
    for t, style in inline_runs(text):
        t = t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        if style == 'bold':
            out.append('<b>%s</b>' % t)
        elif style == 'code':
            out.append('<font color="#8a4b00">%s</font>' % t)
        elif style == 'italic':
            out.append('<i>%s</i>' % t)
        else:
            out.append(t)
    return ''.join(out)
