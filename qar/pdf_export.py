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
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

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
                          bulletFontName=FONT, splitLongWords=True)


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


def _render(entry, upload_folder):
    """(bufor, szer, wys, None) albo (None, 0, 0, opis błędu)."""
    path = os.path.join(upload_folder, entry['filename'])
    try:
        return (*document.render_photo(path, entry['shapes'], entry['rotate'], entry['crop']), None)
    except FileNotFoundError:
        return None, 0, 0, '[brak pliku zdjęcia]'
    except Exception:
        return None, 0, 0, '[nie udało się wczytać zdjęcia]'


def _photo_cell(entry, upload_folder, width):
    caption = _text(entry['caption'], size=8, color=GREY, align=1)
    buf, w, h, error = _render(entry, upload_folder)
    if error:
        return [_text(error, size=8, color=GREY, align=1), caption]
    scale = min(width / w, 225 * mm / h)
    return [Image(buf, width=w * scale, height=h * scale), Spacer(1, 1.5 * mm), caption]


def _photo_rows(photos):
    """Pakuje zdjęcia w rzędy po 12 kolumn, tak samo jak siatka w edytorze."""
    rows, row, used = [], [], 0
    for entry in photos:
        if row and (entry['page_break'] or used + entry['width'] > 12):
            rows.append(row)
            row, used = [], 0
        row.append(entry)
        used += entry['width']
    if row:
        rows.append(row)
    return rows


def _photo_grid(photos, upload_folder, page_w):
    flow = []
    for row in _photo_rows(photos):
        widths = [page_w * entry['width'] / 12 for entry in row]
        cells = [_photo_cell(entry, upload_folder, width - 6) for entry, width in zip(row, widths)]
        rest = page_w - sum(widths)
        if rest > 1:
            cells.append('')
            widths.append(rest)
        table = Table([cells], colWidths=widths)
        table.hAlign = 'LEFT'
        table.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'TOP'), ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                                   ('TOPPADDING', (0, 0), (-1, -1), 6), ('LEFTPADDING', (0, 0), (-1, -1), 3),
                                   ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
        flow.append((row[0]['page_break'], table))
    return flow


def _placed_photos(photos, upload_folder, first_free_page):
    """Układ dowolny: {nr strony: [(wpis, bufor, x, y, szer, wys, błąd)]} w punktach od lewego dołu."""
    page_width, page_height = A4
    pages, unplaced = {}, 0
    for entry in photos:
        buf, w, h, error = _render(entry, upload_folder)
        aspect = w / h if buf else 4 / 3
        place = entry['place']
        if not place:
            place = document.auto_place(unplaced, first_free_page, aspect)
            unplaced += 1
        width = place['w'] * page_width
        height = width / aspect
        x, top = place['x'] * page_width, page_height - place['y'] * page_height
        pages.setdefault(place['page'], []).append((entry, buf, x, top - height, width, height, error))
    return pages


def _overlay_canvas(pages):
    """Płótno, które rysuje zdjęcia na wierzchu strony, tuż przed jej zamknięciem."""
    class OverlayCanvas(Canvas):
        def showPage(self):
            for entry, buf, x, y, width, height, error in pages.get(self.getPageNumber() - 1, []):
                if buf:
                    buf.seek(0)
                    self.drawImage(ImageReader(buf), x, y, width, height)
                else:
                    self.setFillColor(LIGHT)
                    self.rect(x, y, width, height, stroke=0, fill=1)
                label = error or entry['caption']
                if label:
                    paragraph = _text(label, size=8, color=GREY, align=1)
                    _, label_height = paragraph.wrap(width, 40 * mm)
                    paragraph.drawOn(self, x, y - label_height - 1 * mm)
            super().showPage()
    return OverlayCanvas


def build_pdf(report, upload_folder, stored=None, with_photos=True):
    """PDF raportu. `stored` pozwala złożyć podgląd niezapisanych poprawek,
    `with_photos=False` daje same strony z tekstem (tło w edytorze układu dowolnego)."""
    _register_fonts()
    if stored is None:
        stored = report.document.payload if report.document else None
    doc_data = document.build(report, stored)
    fields, hidden = doc_data['fields'], set(doc_data['hidden'])
    page_w = A4[0] - 30 * mm
    photos = [] if 'photos' in hidden else [p for p in doc_data['photos'] if not p['hidden']]
    free = doc_data['layout'] == 'free'
    printed = datetime.now().strftime('%d.%m.%Y %H:%M')

    def footer(canvas, pdf_doc):
        canvas.saveState()
        canvas.setFont(FONT, 7)
        canvas.setFillColor(GREY)
        canvas.drawString(15 * mm, 9 * mm, f'{report.number}  |  Wygenerowano: {printed}  |  RP-Sys')
        canvas.drawRightString(A4[0] - 15 * mm, 9 * mm, f'Strona {pdf_doc.page}')
        canvas.restoreState()

    def story():
        # Elementy ReportLab są jednorazowe, więc każde składanie buduje je od nowa.
        header = Table([[_logo(), _text(DOCUMENT_NAME, font=FONT_BOLD, size=18, color=NAVY, align=2)]],
                       colWidths=[55 * mm, page_w - 55 * mm])
        header.setStyle(TableStyle([('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                    ('RIGHTPADDING', (0, 0), (-1, -1), 0),
                                    ('LINEBELOW', (0, 0), (-1, -1), 1.2, NAVY),
                                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6)]))
        flowables = [header, Spacer(1, 5 * mm)]

        rows = [[_text('Numer raportu', font=FONT_BOLD, color=NAVY),
                 _text(report.number, font=FONT_BOLD, size=11)]]
        for key, label in document.FIELDS:
            value = fields[key]
            if key in hidden or (not value and key in ('zo_number', 'drawing_number')):
                continue
            rows.append([_text(label, font=FONT_BOLD, color=NAVY), _text(value or 'Brak')])
        info = Table(rows, colWidths=[42 * mm, page_w - 42 * mm])
        info.setStyle(TableStyle([('BACKGROUND', (0, 0), (0, -1), LIGHT), ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                  ('GRID', (0, 0), (-1, -1), 0.4, LINE), ('TOPPADDING', (0, 0), (-1, -1), 4),
                                  ('BOTTOMPADDING', (0, 0), (-1, -1), 5), ('LEFTPADDING', (0, 0), (-1, -1), 6)]))
        flowables += [info, Spacer(1, 5 * mm)]

        sections = [(label, doc_data['sections'][key]) for key, label in document.SECTIONS if key not in hidden]
        extra = doc_data['extra']
        if extra['html'] or extra['heading']:
            sections.append((extra['heading'] or 'Uwagi', extra['html']))
        for label, html in sections:
            flow = _rich(html)
            if not flow:
                continue
            flowables.append(KeepTogether([_heading(label, page_w), Spacer(1, 2 * mm), flow[0]]))
            flowables += flow[1:]
            flowables.append(Spacer(1, 4 * mm))

        if photos and with_photos and not free:
            grid = _photo_grid(photos, upload_folder, page_w)
            first_break, first = grid[0]
            if first_break:
                flowables.append(PageBreak())
            flowables.append(KeepTogether([_heading('Dokumentacja fotograficzna', page_w), first]))
            for new_page, table in grid[1:]:
                if new_page:
                    flowables.append(PageBreak())
                flowables.append(table)
        return flowables

    def render(flowables, canvasmaker=Canvas):
        buf = BytesIO()
        pdf = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=12 * mm,
                                bottomMargin=16 * mm, title=f'{report.number} {fields["title"]}',
                                author='RP-Sys', subject=DOCUMENT_NAME)
        pdf.build(flowables, onFirstPage=footer, onLaterPages=footer, canvasmaker=canvasmaker)
        buf.seek(0)
        return buf, pdf.page

    name = file_name(report.number, fields['title'])
    if not (free and photos and with_photos):
        return render(story())[0], name

    _, text_pages = render(story())
    pages = _placed_photos(photos, upload_folder, text_pages)
    flowables = story()
    # Zdjęcia ustawione poza stronami z tekstem dostają własne puste strony.
    for _ in range(max(pages) + 1 - text_pages):
        flowables += [PageBreak(), Spacer(1, 1)]
    return render(flowables, _overlay_canvas(pages))[0], name


def generate_qar_pdf(report, upload_folder):
    buf, name = build_pdf(report, upload_folder)
    return send_file(buf, mimetype='application/pdf', as_attachment=False, download_name=name, max_age=0)
