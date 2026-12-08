#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一份 Markdown 导出为 Word（python-docx）与 PDF（reportlab，内置中文 CID 字体）。

用法:
  python docs/ops/scripts/export_docs.py --template 9001
  python docs/ops/scripts/export_docs.py --src docs/ops/00-总览/templates/OPS-9002-检查表模板-v1.0.md
  python docs/ops/scripts/export_docs.py --template 9003 --format pdf --out-dir <dir>
"""
import argparse
import glob
import os
import sys
import zipfile

from reportlab import rl_config

rl_config.invariant = 1  # 固定创建时间与文档 ID，保证同输入两次导出字节一致

HERE = os.path.dirname(os.path.abspath(__file__))
OPS_ROOT = os.path.dirname(HERE)
REPO_ROOT = os.path.dirname(os.path.dirname(OPS_ROOT))
sys.path.insert(0, HERE)

import mdparse

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

TEMPLATE_IDS = ('9001', '9002', '9003')
FONT = 'STSong-Light'


def title_of(blocks):
    for b in blocks:
        if b['kind'] == 'heading' and b['level'] == 1:
            return b['text']
    return '文档'


def resolve_template(template_id):
    pattern = os.path.join(OPS_ROOT, '00-总览', 'templates', 'OPS-%s-*.md' % template_id)
    hits = sorted(glob.glob(pattern))
    if not hits:
        raise SystemExit('template not found: %s' % pattern)
    return hits[0]


# ---------- Word ----------

def stabilize_docx(path):
    """固定 zip 条目时间戳、顺序与压缩级别，使同输入两次导出的 docx 字节一致。"""
    with zipfile.ZipFile(path, 'r') as src:
        names = src.namelist()
        payload = dict((name, src.read(name)) for name in names)
    order = [name for name in names if name == '[Content_Types].xml']
    order += sorted(name for name in names if name != '[Content_Types].xml')
    tmp = path + '.tmp'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as dst:
        for name in order:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            dst.writestr(info, payload[name])
    os.replace(tmp, path)


def export_docx(blocks, out_path, title):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.left_margin = Cm(2.2)
    sec.right_margin = Cm(2.2)
    sec.top_margin = Cm(2.0)
    sec.bottom_margin = Cm(2.0)

    normal = doc.styles['Normal']
    normal.font.name = '宋体'
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.35

    def east_asia(run, name):
        rpr = run._element.get_or_add_rPr()
        rpr.get_or_add_rFonts().set(qn('w:eastAsia'), name)

    def add_runs(par, text, size=None, bold=False, color=None, mono=False):
        for piece, style in mdparse.inline_runs(text):
            run = par.add_run(piece)
            is_mono = mono or style == 'code'
            run.font.name = 'Consolas' if is_mono else '宋体'
            east_asia(run, '宋体')
            if size:
                run.font.size = Pt(size)
            if bold or style == 'bold':
                run.bold = True
            if style == 'italic':
                run.italic = True
            if is_mono:
                run.font.color.rgb = RGBColor(0x8A, 0x4B, 0x00)
            elif color is not None:
                run.font.color.rgb = color
        return par

    def add_hr():
        par = doc.add_paragraph()
        ppr = par._p.get_or_add_pPr()
        bdr = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        bottom.set(qn('w:val'), 'single')
        bottom.set(qn('w:sz'), '6')
        bottom.set(qn('w:space'), '1')
        bottom.set(qn('w:color'), 'BBBBBB')
        bdr.append(bottom)
        ppr.append(bdr)

    for block in blocks:
        kind = block['kind']
        if kind == 'heading':
            level = min(block['level'], 4)
            par = doc.add_paragraph(style='Heading %d' % level)
            size = {1: 16, 2: 14, 3: 12, 4: 11.5}[level]
            add_runs(par, block['text'], size=size, bold=True, color=RGBColor(0, 0, 0))
        elif kind == 'para':
            add_runs(doc.add_paragraph(), block['text'])
        elif kind == 'list':
            style = 'List Number' if block['ordered'] else 'List Bullet'
            par = doc.add_paragraph(style=style)
            par.paragraph_format.left_indent = Cm(0.75 + 0.5 * block.get('level', 0))
            add_runs(par, block['text'])
        elif kind == 'quote':
            par = doc.add_paragraph()
            par.paragraph_format.left_indent = Cm(0.6)
            add_runs(par, block['text'], size=9.5, color=RGBColor(0x55, 0x55, 0x55))
        elif kind == 'code':
            for line in block['text'].split('\n'):
                par = doc.add_paragraph()
                par.paragraph_format.left_indent = Cm(0.5)
                par.paragraph_format.space_after = Pt(0)
                add_runs(par, line, size=8.5, mono=True)
        elif kind == 'table':
            header = block['header']
            rows = block['rows']
            table = doc.add_table(rows=1, cols=len(header))
            table.style = 'Table Grid'
            table.autofit = True
            for idx, cell_text in enumerate(header):
                cell = table.rows[0].cells[idx]
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
                add_runs(cell.paragraphs[0], cell_text, size=9, bold=True)
            for row in rows:
                cells = table.add_row().cells
                for idx in range(len(header)):
                    value = row[idx] if idx < len(row) else ''
                    cells[idx].paragraphs[0].paragraph_format.space_after = Pt(0)
                    add_runs(cells[idx].paragraphs[0], value, size=9)
            doc.add_paragraph()
        elif kind == 'hr':
            add_hr()

    props = doc.core_properties
    props.title = title
    props.author = '交付角色'
    props.last_modified_by = '交付角色'
    props.comments = '由 export_docs.py 从 Markdown 生成'
    doc.save(out_path)
    stabilize_docx(out_path)


# ---------- PDF ----------

def export_pdf(blocks, out_path, title):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.platypus import (BaseDocTemplate, Frame, HRFlowable, PageTemplate,
                                    Paragraph, Preformatted, Spacer, Table, TableStyle)

    pdfmetrics.registerFont(UnicodeCIDFont(FONT))

    base = ParagraphStyle('base', fontName=FONT, fontSize=10.5, leading=17,
                          spaceAfter=4, wordWrap='CJK', textColor=colors.black)
    styles = {
        'body': base,
        'quote': ParagraphStyle('quote', parent=base, fontSize=9.5, leading=15,
                                leftIndent=10, textColor=colors.HexColor('#555555')),
        'bullet': ParagraphStyle('bullet', parent=base, leftIndent=14, bulletIndent=4),
        'code': ParagraphStyle('code', fontName='Courier', fontSize=8.5, leading=12,
                               leftIndent=8, spaceAfter=2, wordWrap='CJK'),
        'cell': ParagraphStyle('cell', parent=base, fontSize=8.5, leading=12.5, spaceAfter=0),
    }
    heading_spec = {
        1: dict(fontSize=16, leading=24, spaceBefore=4, spaceAfter=10),
        2: dict(fontSize=14, leading=21, spaceBefore=12, spaceAfter=6),
        3: dict(fontSize=12, leading=18, spaceBefore=8, spaceAfter=4),
        4: dict(fontSize=11, leading=17, spaceBefore=6, spaceAfter=3),
    }
    for level, spec in heading_spec.items():
        styles['h%d' % level] = ParagraphStyle('h%d' % level, parent=base, fontName=FONT,
                                               spaceBefore=spec['spaceBefore'],
                                               spaceAfter=spec['spaceAfter'],
                                               fontSize=spec['fontSize'],
                                               leading=spec['leading'])

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont(FONT, 8)
        canvas.setFillColor(colors.HexColor('#666666'))
        canvas.drawString(20 * mm, 12 * mm, title)
        canvas.drawRightString(190 * mm, 12 * mm, '第 %d 页' % doc.page)
        canvas.setStrokeColor(colors.HexColor('#CCCCCC'))
        canvas.line(20 * mm, 15 * mm, 190 * mm, 15 * mm)
        canvas.restoreState()

    doc = BaseDocTemplate(out_path, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm,
                          topMargin=20 * mm, bottomMargin=20 * mm, title=title,
                          author='交付角色', subject='上线与运维文档库')
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id='main')
    doc.addPageTemplates([PageTemplate(id='main', frames=[frame], onPage=on_page)])

    def text_weight(value):
        return sum(2 if ord(ch) > 127 else 1 for ch in value)

    def col_widths(header, rows, avail):
        weights = []
        for idx in range(len(header)):
            values = [header[idx]] + [r[idx] if idx < len(r) else '' for r in rows[:30]]
            weights.append(max(4, min(38, max(text_weight(v) for v in values))))
        total = float(sum(weights))
        return [avail * w / total for w in weights]

    def build_table(block, avail):
        header = block['header']
        rows = block['rows']
        data = [[Paragraph(mdparse.to_markup(h), styles['cell']) for h in header]]
        for row in rows:
            data.append([Paragraph(mdparse.to_markup(row[i] if i < len(row) else ''), styles['cell'])
                         for i in range(len(header))])
        table = Table(data, colWidths=col_widths(header, rows, avail), repeatRows=1)
        table.setStyle(TableStyle([
            ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor('#999999')),
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EFEFEF')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING', (0, 0), (-1, -1), 3),
            ('RIGHTPADDING', (0, 0), (-1, -1), 3),
            ('TOPPADDING', (0, 0), (-1, -1), 2),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ]))
        return table

    story = []
    for block in blocks:
        kind = block['kind']
        if kind == 'heading':
            level = min(block['level'], 4)
            story.append(Paragraph(mdparse.to_markup(block['text']), styles['h%d' % level]))
        elif kind == 'para':
            story.append(Paragraph(mdparse.to_markup(block['text']), styles['body']))
        elif kind == 'list':
            bullet = '%d.' % (0,) if block['ordered'] else '\u2022'
            style = ParagraphStyle('li', parent=styles['bullet'],
                                   leftIndent=14 + 10 * block.get('level', 0))
            prefix = '' if block['ordered'] else '\u2022 '
            story.append(Paragraph(prefix + mdparse.to_markup(block['text']), style))
        elif kind == 'quote':
            story.append(Paragraph(mdparse.to_markup(block['text']), styles['quote']))
        elif kind == 'code':
            text = block['text']
            style = styles['code']
            if any(ord(ch) > 127 for ch in text):
                style = ParagraphStyle('code_cjk', parent=styles['code'], fontName=FONT)
            story.append(Preformatted(text, style))
            story.append(Spacer(1, 3))
        elif kind == 'table':
            story.append(build_table(block, doc.width))
            story.append(Spacer(1, 6))
        elif kind == 'hr':
            story.append(HRFlowable(width='100%', thickness=0.5,
                                    color=colors.HexColor('#BBBBBB'), spaceBefore=4, spaceAfter=6))

    doc.build(story)


def main(argv=None):
    ap = argparse.ArgumentParser(description='export one markdown file to docx and pdf')
    ap.add_argument('--src')
    ap.add_argument('--template', choices=TEMPLATE_IDS)
    ap.add_argument('--format', default='both', choices=('pdf', 'docx', 'both'))
    ap.add_argument('--out-dir', dest='out_dir')
    args = ap.parse_args(argv)
    if not args.src and not args.template:
        ap.error('need --src or --template')
    src = os.path.abspath(args.src) if args.src else resolve_template(args.template)
    if not os.path.isfile(src):
        raise SystemExit('source not found: %s' % src)
    out_dir = args.out_dir or os.path.join(OPS_ROOT, '00-总览', 'exports')
    os.makedirs(out_dir, exist_ok=True)
    with open(src, 'r', encoding='utf-8') as handle:
        blocks = mdparse.parse(handle.read())
    title = title_of(blocks)
    stem = os.path.splitext(os.path.basename(src))[0]
    made = []
    if args.format in ('docx', 'both'):
        target = os.path.join(out_dir, stem + '.docx')
        export_docx(blocks, target, title)
        made.append(target)
    if args.format in ('pdf', 'both'):
        target = os.path.join(out_dir, stem + '.pdf')
        export_pdf(blocks, target, title)
        made.append(target)
    for target in made:
        print('EXPORT %-4s %s %d bytes' % (os.path.splitext(target)[1].lstrip('.'),
                                          os.path.relpath(target, REPO_ROOT).replace(os.sep, '/'),
                                          os.path.getsize(target)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
