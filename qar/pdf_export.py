"""PDF "Raport produkcyjny" z poprawkami zapisanymi w edytorze dokumentu."""
import os
import re
from datetime import datetime
from html import escape
from io import BytesIO

from flask import send_file
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from . import document

NAVY = colors.HexColor('#1a3a5c')
LIGHT = colors.HexColor('#eaf2f8')
LINE = colors.HexColor('#d0dce8')
GREY = colors.HexColor('#5f6b7a')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(BASE_DIR, 'fonts')
# Kubiak i Profit System obok siebie.
LOGO_PATH = os.path.join(BASE_DIR, 'static', 'logo-mark.png')
DOCUMENT_NAME = 'Raport produkcyjny'
FONT, FONT_BOLD = 'DejaVu', 'DejaVu-Bold'
_FONTS_REGISTERED = False


def _register_fonts():
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    for name, filename in ((FONT, 'DejaVuSans.ttf'), (FONT_BOLD, 'DejaVuSans-Bold.ttf'),
                           ('DejaVu-Oblique', 'DejaVuSans-Oblique.ttf'),
                           ('DejaVu-BoldOblique', 'DejaVuSans-BoldOblique.ttf')):
        pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, filename)))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD, italic='DejaVu-Oblique',
                                  boldItalic='DejaVu-BoldOblique')
    _FONTS_REGISTERED = True


def file_name(number, title):
    """Numer i tytuł w nazwie pliku, żeby raport łatwo znaleźć na dysku."""
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', ' ', str(title or ''))
    title = ' '.join(title.split())[:100].rstrip('. ')
    number = re.sub(r'[\\/:*?"<>|]+', '-', str(number))
    return f'{number} {title}.pdf' if title else f'{number}.pdf'


def _style(size=9, font=FONT, color=colors.black, align=0, indent=0):
    return ParagraphStyle('p', fontName=font, fontSize=size, leading=size * 1.4, textColor=color,
                          alignment=align, leftIndent=indent, bulletIndent=max(0, indent - 8),
                          splitLongWords=True)


def _text(value, **kw):
    return Paragraph(escape(str(value or ''), quote=False), _style(**kw))


def _logo():
    if not os.path.exists(LOGO_PATH):
        return ''
    return Image(LOGO_PATH, width=50 * mm, height=25 * mm, kind='proportional', mask='auto')


def _heading(title, width):
    bar = Table([[_text(title, font=FONT_BOLD, size=10, color=colors.white)]], colWidths=[width])
    bar.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, -1), NAVY), ('TOPPADDING', (0, 0), (-1, -1), 4),
                             ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LEFTPADDING', (0, 0), (-1, -1), 8)]))
    bar.keepWithNext = True
    return bar


def _rich(html):
    flow = []
    for kind, inner in document.rich_blocks(html):
        if kind == 'li':
            flow.append(Paragraph(inner, _style(indent=16), bulletText='•'))
        elif inner:
            flow.append(Paragraph(inner, _style(indent=6)))
        else:
            flow.append(Spacer(1, 3 * mm))
    return flow


def _photo_cell(entry, upload_folder, width, max_height):
    path = os.path.join(upload_folder, entry['filename'])
    caption = _text(entry['caption'], size=8, color=GREY, align=1)
    try:
        buf, w, h = document.render_photo(path, entry['shapes'])
    except FileNotFoundError:
        return [_text('[brak pliku zdjęcia]', size=8, color=GREY, align=1), caption]
    except Exception:
        return [_text('[nie udało się wczytać zdjęcia]', size=8, color=GREY, align=1), caption]
    scale = min(width / w, max_height / h)
    return [Image(buf, width=w * scale, height=h * scale), Spacer(1, 1.5 * mm), caption]


def _photo_grid(photos, upload_folder, page_w):
    rows, pending = [], []

    def add_row(cells, widths):
        table = Table([cells], colWidths=widths)
        table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                   ('TOPPADDING', (0, 0), (-1, -1), 6), ('LEFTPADDING', (0, 0), (-1, -1), 3),
                                   ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
        rows.append(table)

    half = [page_w / 2, page_w / 2]

    def flush():
        if pending:
            add_row(pending + [''] * (2 - len(pending)), half)
            pending.clear()

    for entry in photos:
        if entry['size'] == 'full':
            flush()
            add_row([_photo_cell(entry, upload_folder, page_w - 6, 130 * mm)], [page_w])
        else:
            pending.append(_photo_cell(entry, upload_folder, page_w / 2 - 6, 75 * mm))
            if len(pending) == 2:
                flush()
    flush()
    return rows


def build_pdf(report, upload_folder):
    _register_fonts()
    stored = report.document.payload if report.document else None
    doc_data = document.build(report, stored)
    fields, hidden = doc_data['fields'], set(doc_data['hidden'])

    buf = BytesIO()
    pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm,
                            bottomMargin=16 * mm, title=f'{report.number} {fields["title"]}',
                            author='RP-Sys', subject=DOCUMENT_NAME)
    page_w = A4[0] - 30 * mm

    header = Table([[_logo(), _text(DOCUMENT_NAME, font=FONT_BOLD, size=18, color=NAVY, align=2)]],
                   colWidths=[55 * mm, page_w - 55 * mm])
    header.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                                ('LINEBELOW', (0, 0), (-1, -1), 1.2, NAVY),
                                ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
    story = [header, Spacer(1, 5 * mm)]

    rows = [[_text('Numer raportu', font=FONT_BOLD, color=NAVY), _text(report.number, font=FONT_BOLD, size=11)]]
    for key, label in document.FIELDS:
        value = fields[key]
        if key in hidden or (not value and key in ('zo_number', 'drawing_number')):
            continue
        rows.append([_text(label, font=FONT_BOLD, color=NAVY), _text(value or 'Brak')])
    info = Table(rows, colWidths=[42 * mm, page_w - 42 * mm])
    info.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, -1), LIGHT), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                              ('GRID', (0, 0), (-1, -1), 0.4, LINE), ('TOPPADDING', (0, 0), (-1, -1), 4),
                              ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
    story += [info, Spacer(1, 5 * mm)]

    sections = [(label, doc_data['sections'][key]) for key, label in document.SECTIONS if key not in hidden]
    extra = doc_data['extra']
    if extra['html'] or extra['heading']:
        sections.append((extra['heading'] or 'Uwagi', extra['html']))
    for label, html in sections:
        flow = _rich(html)
        if not flow:
            continue
        story.append(KeepTogether([_heading(label, page_w), Spacer(1, 2 * mm), flow[0]]))
        story += flow[1:]
        story.append(Spacer(1, 4 * mm))

    photos = [] if 'photos' in hidden else [p for p in doc_data['photos'] if not p['hidden']]
    if photos:
        grid = _photo_grid(photos, upload_folder, page_w)
        story.append(KeepTogether([_heading('Dokumentacja fotograficzna', page_w), grid[0]]))
        story += grid[1:]

    printed = datetime.now().strftime('%d.%m.%Y %H:%M')

    def footer(canvas, pdf_doc):
        canvas.saveState()
        canvas.setFont(FONT, 7)
        canvas.setFillColor(GREY)
        canvas.drawString(15 * mm, 9 * mm, f'{report.number}  |  Wygenerowano: {printed}  |  RP-Sys')
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f'Strona {pdf_doc.page}')
        canvas.restoreState()

    pdf.build(story, onFirstPage=footer, onLaterPages=footer)
    buf.seek(0)
    return buf, file_name(report.number, fields['title'])


def generate_qar_pdf(report, upload_folder):
    buf, name = build_pdf(report, upload_folder)
    return send_file(buf, mimetype='application/pdf', as_attachment=False, download_name=name, max_age=0)
