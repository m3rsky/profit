"""Wykresy i wskaźniki Porannego Briefingu: jedna specyfikacja dla ekranu (Chart.js) i PDF (ReportLab).

`build_charts(payload)` bierze zanonimizowany payload briefingu (ten sam, który dostaje AI,
zapisany w `DailyBriefing.raw_aggregated_data`) i zwraca listę wykresów w stałej kolejności.
Puste wykresy są pomijane, numeracja (`nr`) obejmuje tylko wykresy, które istnieją, a tekst AI
odwołuje się do tych numerów.

Specyfikacja wykresu:
    {'nr', 'id', 'title', 'kind': 'bar' | 'hbar' | 'line', 'unit': '' | '%' | 'min',
     'labels': [...], 'series': [{'name', 'color', 'values': [...]}],
     'table': {'headers': [...], 'rows': [[...]]}, 'note': 'opcjonalny dopisek'}

Podpięcie nowego źródła (np. Kontroli etapowej): funkcja budująca specyfikację dopisana do
`CHART_BUILDERS` (oraz źródło danych w `briefing_service.SOURCES`).
"""
from datetime import date

# Kolory z logo Kubiak i Profit System (granat i morski) oraz kolory znaczeń z DESIGN.md.
COLORS = {
    'primary': '#1a5276',    # granat logo
    'secondary': '#1a6e8a',  # morski
    'light': '#5b9bc4',      # jasny niebieski
    'steel': '#7f8c9b',      # stalowy szary z logo
    'ok': '#17623A',
    'ng': '#B3261E',
    'warn': '#8A4B00',
}

MONTHS = ['sty', 'lut', 'mar', 'kwi', 'maj', 'cze', 'lip', 'sie', 'wrz', 'paź', 'lis', 'gru']


def fmt_num(value, digits=0):
    """Liczba z przecinkiem dziesiętnym i spacją tysięcy ('1 234,5'); None to myślnik."""
    if value is None:
        return '-'
    text = f'{value:,.{digits}f}'.replace(',', ' ').replace('.', ',')
    return text


def fmt_pct(value, digits=1):
    return '-' if value is None else fmt_num(value, digits) + ' %'


def fmt_duration(seconds):
    if seconds is None:
        return '-'
    seconds = int(seconds)
    if seconds < 60:
        return '< 1 min'
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f'{h} h {m} min' if h else f'{m} min'


def bucket_label(iso, granularity):
    d = date.fromisoformat(iso)
    if granularity == 'month':
        return f'{MONTHS[d.month - 1]} {d.year}'
    if granularity == 'week':
        return f'tydz. {d.day:02d}.{d.month:02d}'
    return f'{d.day:02d}.{d.month:02d}'


def _clip(text, limit=34):
    text = str(text)
    return text if len(text) <= limit else text[:limit - 1] + '…'


def _chart(chart_id, title, kind, labels, series, table, unit='', note=None):
    return {'id': chart_id, 'title': title, 'kind': kind, 'unit': unit, 'labels': labels,
            'series': series, 'table': table, 'note': note}


def _series(name, color, values):
    return {'name': name, 'color': COLORS[color], 'values': values}


# ── Wykresy w czasie ─────────────────────────────────────────────────────────

def _trend_chart(payload, chart_id, title, kind, key, name, color):
    t = payload.get('trendy') or {}
    values = t.get(key) or []
    if not values or not any(values):
        return None
    gran = t.get('granulacja', 'day')
    labels = [bucket_label(d, gran) for d in t['okresy']]
    rows = [[lab, fmt_num(v)] for lab, v in zip(labels, values) if v]
    return _chart(chart_id, title, kind, labels, [_series(name, color, values)],
                  {'headers': ['Okres', name], 'rows': rows})


def chart_lists_over_time(payload):
    return _trend_chart(payload, 'listy_w_czasie', 'Zakończone listy kontrolne w czasie', 'bar',
                        'listy_zakonczone', 'Listy zakończone', 'primary')


def chart_ng_over_time(payload):
    t = payload.get('trendy') or {}
    ok, ng = t.get('punkty_ok') or [], t.get('punkty_ng') or []
    if not any(ng):
        return None
    gran = t.get('granulacja', 'day')
    labels = [bucket_label(d, gran) for d in t['okresy']]
    values, rows = [], []
    for lab, o, n in zip(labels, ok, ng):
        scored = o + n
        pct = round(n / scored * 100, 1) if scored else None
        values.append(pct)
        if scored:
            rows.append([lab, fmt_num(o), fmt_num(n), fmt_pct(pct)])
    return _chart('ng_w_czasie', 'Udział punktów NG w czasie', 'line', labels,
                  [_series('Punkty NG', 'ng', values)],
                  {'headers': ['Okres', 'Punkty OK', 'Punkty NG', 'NG %'], 'rows': rows}, unit='%',
                  note='Przedziały bez ocenionych punktów są pominięte na wykresie.')


def chart_reports_over_time(payload):
    return _trend_chart(payload, 'rp_w_czasie', 'Nowe raporty produkcyjne w czasie', 'bar',
                        'raporty_produkcyjne_nowe', 'Nowe raporty', 'secondary')


# ── Rankingi ─────────────────────────────────────────────────────────────────

def chart_pareto_ng(payload):
    tasks = (payload.get('kontrola_jakosci') or {}).get('top_ng_tasks') or []
    if not tasks:
        return None
    total_ng = ((payload.get('kontrola_jakosci') or {}).get('result_counts') or {}).get('ng') or \
        sum(t['count'] for t in tasks)
    rows, cumulative = [], 0
    for i, t in enumerate(tasks, 1):
        cumulative += t['count']
        rows.append([str(i), t['title'], fmt_num(t['count']),
                     fmt_pct(t['count'] / total_ng * 100 if total_ng else None),
                     fmt_pct(cumulative / total_ng * 100 if total_ng else None)])
    return _chart('pareto_ng', 'Najczęstsze punkty NG (Pareto)', 'hbar',
                  [_clip(t['title']) for t in tasks],
                  [_series('Liczba NG', 'ng', [t['count'] for t in tasks])],
                  {'headers': ['#', 'Punkt', 'NG', 'Udział', 'Narastająco'], 'rows': rows})


def _count_chart(chart_id, title, counts, name, color, header, labeler=None):
    if not counts:
        return None
    items = sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0])))
    total = sum(v for _, v in items)
    labels = [labeler(k) if labeler else str(k) for k, _ in items]
    rows = [[lab, fmt_num(v), fmt_pct(v / total * 100 if total else None)]
            for lab, (_, v) in zip(labels, items)]
    return _chart(chart_id, title, 'hbar', [_clip(lab) for lab in labels],
                  [_series(name, color, [v for _, v in items])],
                  {'headers': [header, 'Raporty', 'Udział'], 'rows': rows})


STATUS_LABELS = {'open': 'Otwarty', 'in_progress': 'W toku', 'closed': 'Zamknięty'}


def chart_rp_categories(payload):
    return _count_chart('rp_kategorie', 'Raporty produkcyjne wg kategorii',
                        (payload.get('raporty_produkcyjne') or {}).get('by_category'),
                        'Raporty', 'primary', 'Kategoria')


def chart_rp_departments(payload):
    return _count_chart('rp_dzialy', 'Raporty produkcyjne wg działu',
                        (payload.get('raporty_produkcyjne') or {}).get('by_department'),
                        'Raporty', 'secondary', 'Dział')


def chart_rp_status(payload):
    return _count_chart('rp_status', 'Raporty produkcyjne wg statusu',
                        (payload.get('raporty_produkcyjne') or {}).get('by_status'),
                        'Raporty', 'steel', 'Status', labeler=lambda k: STATUS_LABELS.get(k, k))


def _ng_rank_chart(chart_id, title, rows, header, minimum=10, name='NG %'):
    rows = rows or []
    rows = [r for r in rows if r.get('ng_proc') is not None]
    if not rows or not any(r['ng_proc'] for r in rows):
        return None
    return _chart(chart_id, title, 'hbar', [_clip(r['nazwa']) for r in rows],
                  [_series(name, 'ng', [r['ng_proc'] for r in rows])],
                  {'headers': [header, 'Listy', 'Punkty OK', 'Punkty NG', 'NG %'],
                   'rows': [[r['nazwa'], fmt_num(r['listy']), fmt_num(r['ok']),
                             fmt_num(r['ng']), fmt_pct(r['ng_proc'])] for r in rows]},
                  unit='%',
                  note=f'Tylko pozycje z co najmniej {minimum} ocenionymi punktami.')


def chart_templates_ng(payload):
    rows = ((payload.get('rozbicia') or {}).get('wg_szablonu')) or []
    rows = sorted(rows, key=lambda r: -(r.get('ng_proc') or 0))
    chart = _ng_rank_chart('szablony_ng', 'Udział punktów NG wg szablonu listy', rows, 'Szablon', 1)
    if chart:
        chart['note'] = None
    return chart


def chart_templates_time(payload):
    rows = [r for r in ((payload.get('rozbicia') or {}).get('wg_szablonu')) or []
            if r.get('sredni_czas_s')]
    if not rows:
        return None
    rows = sorted(rows, key=lambda r: -r['sredni_czas_s'])
    return _chart('szablony_czas', 'Średni czas kontroli wg szablonu listy (min)', 'hbar',
                  [_clip(r['nazwa']) for r in rows],
                  [_series('Średni czas (min)', 'light', [round(r['sredni_czas_s'] / 60, 1) for r in rows])],
                  {'headers': ['Szablon', 'Listy', 'Średni czas'],
                   'rows': [[r['nazwa'], fmt_num(r['listy']), fmt_duration(r['sredni_czas_s'])]
                            for r in rows]}, unit='min')


def chart_clients_ng(payload):
    r = payload.get('rozbicia') or {}
    return _ng_rank_chart('klienci_ng', 'Udział punktów NG wg klienta', r.get('wg_klienta'),
                          'Klient', r.get('minimum_ocenionych_punktow', 10))


def chart_products_ng(payload):
    r = payload.get('rozbicia') or {}
    return _ng_rank_chart('produkty_ng', 'Udział punktów NG wg produktu', r.get('wg_produktu'),
                          'Produkt', r.get('minimum_ocenionych_punktow', 10))


def chart_installers_ng(payload):
    rows = ((payload.get('montaz') or {}).get('wg_montera')) or []
    rows = [r for r in rows if r.get('ng_proc') is not None]
    if not rows or not any(r['ng'] for r in rows):
        return None
    return _chart('montaz_ng', 'Udział punktów NG wg montera', 'hbar',
                  [r['label'] for r in rows],
                  [_series('NG %', 'ng', [r['ng_proc'] for r in rows])],
                  {'headers': ['Monter', 'Punkty OK', 'Punkty NG', 'NG %'],
                   'rows': [[r['label'], fmt_num(r['ok']), fmt_num(r['ng']), fmt_pct(r['ng_proc'])]
                            for r in rows]}, unit='%',
                  note='Monterzy są oznaczeni pseudonimami.')


# Kolejność wykresów w briefingu. Kontrolę etapową dopisz tu (i źródło w SOURCES).
CHART_BUILDERS = [
    chart_lists_over_time,
    chart_ng_over_time,
    chart_pareto_ng,
    chart_templates_ng,
    chart_templates_time,
    chart_clients_ng,
    chart_products_ng,
    chart_installers_ng,
    chart_reports_over_time,
    chart_rp_categories,
    chart_rp_departments,
    chart_rp_status,
]


def build_charts(payload):
    """Lista wykresów z numerami od 1; pomija te bez danych albo gdy payload jest starego typu."""
    charts = []
    for builder in CHART_BUILDERS:
        try:
            chart = builder(payload)
        except (KeyError, TypeError, ValueError):
            chart = None
        if chart:
            chart['nr'] = len(charts) + 1
            charts.append(chart)
    return charts


# ── Wskaźniki (kafelki) ──────────────────────────────────────────────────────

def _format_kpi_value(kpi):
    v, unit = kpi.get('wartosc'), kpi.get('jednostka')
    if v is None:
        return '-'
    if unit == 's':
        return fmt_duration(v)
    if unit == '%':
        return fmt_pct(v)
    return fmt_num(v)


def _format_kpi_change(kpi):
    """(tekst, ton) ton: good | bad | neutral | none."""
    change = kpi.get('zmiana')
    if change is None:
        return ('brak porównania', 'none')
    if change == 0:
        return ('bez zmian', 'neutral')
    sign = '+' if change > 0 else '-'
    suffix = ' p.p.' if kpi.get('zmiana_typ') == 'pp' else ' %'
    text = f'{sign}{fmt_num(abs(change), 1)}{suffix}'
    good = kpi.get('dobry_kierunek')
    if good is None:
        return (text, 'neutral')
    improved = (change < 0) == (good == 'down')
    return (text, 'good' if improved else 'bad')


def build_kpis(payload):
    """Kafelki wskaźników gotowe do pokazania: etykieta, wartość, zmiana i ton."""
    out = []
    for kpi in payload.get('kpi') or []:
        text, tone = _format_kpi_change(kpi)
        out.append({'id': kpi['id'], 'label': kpi['etykieta'], 'value': _format_kpi_value(kpi),
                    'change': text, 'tone': tone,
                    'previous': None if kpi.get('poprzednio') is None else
                    (fmt_duration(kpi['poprzednio']) if kpi.get('jednostka') == 's'
                     else fmt_pct(kpi['poprzednio']) if kpi.get('jednostka') == '%'
                     else fmt_num(kpi['poprzednio']))})
    return out
