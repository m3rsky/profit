"""Dokument "Raport produkcyjny": treść do druku z poprawkami użytkownika.

Raport zostaje bez zmian. W `QARDocument.data` zapisywane są tylko różnice względem raportu
(pola, sekcje, zdjęcia: kolejność, podpis, rozmiar, ukrycie, zaznaczenia), więc nietknięte
fragmenty dalej pochodzą z raportu.
"""
import os
import re
from html import escape
from html.parser import HTMLParser
from io import BytesIO

from PIL import Image as PILImage, ImageDraw, ImageFont, ImageOps

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOLD_FONT = os.path.join(BASE_DIR, 'fonts', 'DejaVuSans-Bold.ttf')

FIELDS = (
    ('zo_number', 'Numer ZO'),
    ('drawing_number', 'Numer rysunku'),
    ('title', 'Tytuł'),
    ('category', 'Kategoria'),
    ('location', 'Lokalizacja / obiekt'),
    ('employee', 'Osoba odpowiedzialna'),
    ('author', 'Autor'),
)
SECTIONS = (
    ('description', 'Opis problemu'),
    ('findings', 'Wnioski'),
    ('resolution', 'Działania naprawcze / rozwiązanie'),
)
COLORS = ('#d60000', '#ffd400', '#008a2e', '#0057d8', '#000000', '#ffffff')
TOOLS = ('arrow', 'ellipse', 'rect', 'pen', 'text')
# Grubość linii i wielkość tekstu jako ułamek dłuższego boku zdjęcia (te same w edytorze).
LINE_WIDTHS = {1: 0.004, 2: 0.008, 3: 0.014}
TEXT_SIZES = {1: 0.035, 2: 0.055, 3: 0.08}

MAX_FIELD = 500
MAX_SECTION = 20000
MAX_SHAPES = 200
MAX_POINTS = 2000
MAX_TEXT = 200
RENDER_MAX_SIDE = 2000


class DocumentError(ValueError):
    pass


# ── Tekst z formatowaniem ────────────────────────────────────────────────────

class _Rich(HTMLParser):
    """Zostawia tylko akapity, punkty listy oraz pogrubienie, kursywę i podkreślenie."""
    INLINE = {'b': 'b', 'strong': 'b', 'i': 'i', 'em': 'i', 'u': 'u'}
    BLOCK = ('p', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'tr')
    DROP = ('script', 'style', 'head', 'title')

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []          # [(rodzaj, html)]
        self.parts = []
        self.open = []
        self.kind = 'p'
        self.list_depth = 0
        self.dropping = 0

    def _flush(self, keep_empty=False):
        inner = ''.join(self.parts)
        if re.sub(r'<[^>]+>', '', inner).strip():
            inner += ''.join(f'</{t}>' for t in reversed(self.open))
            self.blocks.append((self.kind, inner))
        elif keep_empty and self.blocks:
            self.blocks.append(('p', ''))
        self.parts = [f'<{t}>' for t in self.open]

    def handle_starttag(self, tag, attrs):
        if tag in self.DROP:
            self.dropping += 1
        elif tag in self.INLINE:
            name = self.INLINE[tag]
            self.open.append(name)
            self.parts.append(f'<{name}>')
        elif tag in ('ul', 'ol'):
            self._flush()
            self.list_depth += 1
        elif tag in self.BLOCK:
            self._flush()
            self.kind = 'li' if tag == 'li' else 'p'
        elif tag == 'br':
            self._flush(keep_empty=True)

    def handle_endtag(self, tag):
        if tag in self.DROP:
            self.dropping = max(0, self.dropping - 1)
        elif tag in self.INLINE:
            name = self.INLINE[tag]
            if name in self.open:
                # Zamyka tagi w poprawnej kolejności, także przy źle zagnieżdżonym wejściu.
                reopen = []
                while self.open:
                    last = self.open.pop()
                    self.parts.append(f'</{last}>')
                    if last == name:
                        break
                    reopen.append(last)
                for t in reversed(reopen):
                    self.open.append(t)
                    self.parts.append(f'<{t}>')
        elif tag in ('ul', 'ol'):
            self._flush()
            self.list_depth = max(0, self.list_depth - 1)
            self.kind = 'p'
        elif tag in self.BLOCK:
            self._flush()
            self.kind = 'p'

    def handle_data(self, data):
        if self.dropping:
            return
        for i, line in enumerate(data.replace('\r', '').split('\n')):
            if i:
                self._flush(keep_empty=True)
            self.parts.append(escape(line, quote=False))

    def result(self):
        self._flush()
        while self.blocks and not self.blocks[-1][1]:
            self.blocks.pop()
        return self.blocks


def rich_blocks(html):
    parser = _Rich()
    parser.feed(str(html or '')[:MAX_SECTION * 3])
    parser.close()
    return parser.result()


def sanitize_rich(html):
    out, in_list = [], False
    for kind, inner in rich_blocks(html):
        if kind == 'li' and not in_list:
            out.append('<ul>')
            in_list = True
        elif kind != 'li' and in_list:
            out.append('</ul>')
            in_list = False
        out.append(f'<li>{inner}</li>' if kind == 'li' else f'<p>{inner or "<br>"}</p>')
    if in_list:
        out.append('</ul>')
    return ''.join(out)


def plain_to_rich(text):
    return sanitize_rich(escape(str(text or ''), quote=False))


# ── Zaznaczenia na zdjęciach ─────────────────────────────────────────────────

def _unit(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise DocumentError('Nieprawidłowe zaznaczenie na zdjęciu.')
    if number != number:  # NaN
        raise DocumentError('Nieprawidłowe zaznaczenie na zdjęciu.')
    return round(min(1.0, max(0.0, number)), 4)


def clean_shapes(shapes):
    if not isinstance(shapes, list) or len(shapes) > MAX_SHAPES:
        raise DocumentError('Za dużo zaznaczeń na zdjęciu.')
    out = []
    for raw in shapes:
        if not isinstance(raw, dict) or raw.get('type') not in TOOLS:
            raise DocumentError('Nieprawidłowe zaznaczenie na zdjęciu.')
        color = raw.get('color') if raw.get('color') in COLORS else COLORS[0]
        size = raw.get('size') if raw.get('size') in (1, 2, 3) else 2
        points = raw.get('points')
        if not isinstance(points, list) or not points or len(points) > MAX_POINTS:
            raise DocumentError('Nieprawidłowe zaznaczenie na zdjęciu.')
        clean = []
        for point in points:
            if not isinstance(point, (list, tuple)) or len(point) != 2:
                raise DocumentError('Nieprawidłowe zaznaczenie na zdjęciu.')
            clean.append([_unit(point[0]), _unit(point[1])])
        shape = {'type': raw['type'], 'color': color, 'size': size, 'points': clean}
        if raw['type'] == 'text':
            text = str(raw.get('text') or '').strip()[:MAX_TEXT]
            if not text:
                continue
            shape['text'] = text
        elif len(clean) < 2:
            continue
        out.append(shape)
    return out


def _draw(image, shapes):
    draw = ImageDraw.Draw(image)
    w, h = image.size
    side = max(w, h)
    for shape in shapes:
        pts = [(x * w, y * h) for x, y in shape['points']]
        color = shape['color']
        width = max(1, round(LINE_WIDTHS[shape['size']] * side))
        kind = shape['type']
        if kind == 'pen':
            draw.line(pts, fill=color, width=width, joint='curve')
            for x, y in (pts[0], pts[-1]):
                draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=color)
        elif kind in ('rect', 'ellipse'):
            (x1, y1), (x2, y2) = pts[0], pts[-1]
            box = (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
            (draw.rectangle if kind == 'rect' else draw.ellipse)(box, outline=color, width=width)
        elif kind == 'arrow':
            (x1, y1), (x2, y2) = pts[0], pts[-1]
            dx, dy = x2 - x1, y2 - y1
            length = (dx * dx + dy * dy) ** 0.5
            if length < 1:
                continue
            ux, uy = dx / length, dy / length
            head = min(length, width * 4.5)
            bx, by = x2 - ux * head, y2 - uy * head
            draw.line((x1, y1, bx, by), fill=color, width=width)
            draw.polygon([(x2, y2), (bx - uy * head * 0.55, by + ux * head * 0.55),
                          (bx + uy * head * 0.55, by - ux * head * 0.55)], fill=color)
        elif kind == 'text':
            size = max(10, round(TEXT_SIZES[shape['size']] * side))
            font = ImageFont.truetype(BOLD_FONT, size)
            outline = '#000000' if color in ('#ffffff', '#ffd400') else '#ffffff'
            draw.text(pts[0], shape['text'], fill=color, font=font,
                      stroke_width=max(1, size // 12), stroke_fill=outline)


def render_photo(path, shapes):
    """Zdjęcie z obrotem wg EXIF i naniesionymi zaznaczeniami jako JPEG w pamięci: (bufor, szer, wys)."""
    with PILImage.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
    if max(image.size) > RENDER_MAX_SIDE:
        image.thumbnail((RENDER_MAX_SIDE, RENDER_MAX_SIDE))
    if shapes:
        _draw(image, shapes)
    buf = BytesIO()
    image.save(buf, 'JPEG', quality=85)
    buf.seek(0)
    return buf, image.size[0], image.size[1]


# ── Dokument ─────────────────────────────────────────────────────────────────

def original_fields(report):
    employee = report.employee
    author = report.author.username if report.author else ''
    if report.created_at:
        author += f' ({report.created_at.strftime("%d.%m.%Y %H:%M")})'
    return {
        'zo_number': report.zo_number or '',
        'drawing_number': report.drawing_number or '',
        'title': report.title or '',
        'category': report.category or '',
        'location': report.location or '',
        'employee': f'{employee.name} ({employee.department.name})' if employee else '',
        'author': author,
    }


def original_sections(report):
    return {key: plain_to_rich(getattr(report, key)) for key, _ in SECTIONS}


def build(report, stored=None):
    """Dokument widoczny w edytorze i w PDF: raport z naniesionymi poprawkami."""
    stored = stored or {}
    fields = original_fields(report)
    fields.update(stored.get('fields', {}))
    sections = original_sections(report)
    sections.update(stored.get('sections', {}))
    extra = stored.get('extra') or {'heading': '', 'html': ''}
    photos = {p.id: p for p in report.photos.all()}
    saved = [e for e in stored.get('photos', [])
             if e['id'] in photos and e.get('filename') == photos[e['id']].filename]
    known = {e['id'] for e in saved}
    entries = saved + [{'id': pid} for pid in sorted(photos) if pid not in known]
    merged = []
    for entry in entries:
        photo = photos[entry['id']]
        caption = entry.get('caption')
        merged.append({
            'id': photo.id,
            'filename': photo.filename,
            'caption': (photo.caption or '') if caption is None else caption,
            'hidden': bool(entry.get('hidden')),
            'size': entry.get('size') or 'half',
            'shapes': entry.get('shapes') or [],
        })
    return {'fields': fields, 'sections': sections, 'extra': extra,
            'hidden': list(stored.get('hidden', [])), 'photos': merged}


def clean(report, payload):
    """Sprawdza dane z edytora i zwraca tylko to, co różni się od raportu."""
    if not isinstance(payload, dict):
        raise DocumentError('Nieprawidłowe dane dokumentu.')
    fields_in = payload.get('fields') or {}
    sections_in = payload.get('sections') or {}
    photos_in = payload.get('photos') or []
    extra_in = payload.get('extra') or {}
    if not all(isinstance(x, dict) for x in (fields_in, sections_in, extra_in)) or not isinstance(photos_in, list):
        raise DocumentError('Nieprawidłowe dane dokumentu.')

    fields = {}
    original = original_fields(report)
    for key, _ in FIELDS:
        if key in fields_in:
            value = ' '.join(str(fields_in[key]).split())[:MAX_FIELD]
            if value != ' '.join(original[key].split()):
                fields[key] = value

    sections = {}
    original = original_sections(report)
    for key, label in SECTIONS:
        if key in sections_in:
            value = sanitize_rich(sections_in[key])
            if len(value) > MAX_SECTION:
                raise DocumentError(f'Sekcja „{label}” jest za długa.')
            if value != original[key]:
                sections[key] = value

    extra = {'heading': ' '.join(str(extra_in.get('heading') or '').split())[:MAX_FIELD],
             'html': sanitize_rich(extra_in.get('html'))}
    if len(extra['html']) > MAX_SECTION:
        raise DocumentError('Dodatkowa sekcja jest za długa.')

    allowed = {key for key, _ in SECTIONS} | {key for key, _ in FIELDS} | {'photos'}
    hidden = [k for k in (payload.get('hidden') or []) if isinstance(k, str) and k in allowed]

    own = {p.id: p for p in report.photos.all()}
    photos, seen = [], set()
    for entry in photos_in:
        if not isinstance(entry, dict) or entry.get('id') not in own or entry['id'] in seen:
            continue
        seen.add(entry['id'])
        item = {'id': entry['id'], 'filename': own[entry['id']].filename, 'hidden': bool(entry.get('hidden')),
                'size': 'full' if entry.get('size') == 'full' else 'half',
                'shapes': clean_shapes(entry.get('shapes') or [])}
        caption = entry.get('caption')
        if caption is not None:
            caption = ' '.join(str(caption).split())[:MAX_TEXT]
            if caption != (own[entry['id']].caption or ''):
                item['caption'] = caption
        photos.append(item)

    data = {'fields': fields, 'sections': sections, 'hidden': hidden, 'photos': photos}
    if extra['heading'] or extra['html']:
        data['extra'] = extra
    return data
