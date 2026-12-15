"""Agregacja danych, anonimizacja i wywołanie Claude API dla modułu 'Poranny Briefing'."""
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta

import anthropic
from flask import current_app
from sqlalchemy import and_, case, func

from models import (ChecklistTemplate, DepartmentEmployee, Installer, QARReport, Report,
                    ReportItem, ReportItemInstaller, Task, User, db)

MODEL_NAME = 'claude-sonnet-5'

SYSTEM_PROMPT = """Jesteś analitykiem jakości i produkcji w firmie produkującej szafy metalowe \
(spawanie, obróbka blachy, kontrola jakości, montaż).

Otrzymujesz WYŁĄCZNIE zagregowane dane liczbowe w formacie JSON za wybrany okres. Wszystkie \
identyfikatory w danych (np. "Monter #3", "Kontroler #1") to pseudonimy, używaj ich dosłownie, \
nigdy nie wymyślaj prawdziwych imion ani nazwisk i nie zakładaj, że reprezentują konkretną osobę \
poza tym pseudonimem.

W danych są: kpi (wskaźniki z porównaniem do poprzedniego okresu o tej samej długości), trendy \
(szeregi liczb w czasie, pole granulacja mówi, czy punkt to dzień, tydzień czy miesiąc), rozbicia \
(wg szablonu, klienta i produktu), montaz oraz listę wykresow (nr i tytuł), które użytkownik widzi \
obok Twojej analizy.

Przeanalizuj WYŁĄCZNIE podane dane (bez zmyślania faktów spoza nich) i przygotuj raport \
w języku polskim, w formacie Markdown, z dokładnie pięcioma sekcjami w tej kolejności:

## Podsumowanie
Zwięzłe podsumowanie stanu jakości i produkcji w tym okresie, z kluczowymi liczbami.

## Co się poprawiło
Wskaźniki, które poprawiły się względem poprzedniego okresu (podaj liczby i zmianę). Jeśli nic \
się nie poprawiło lub brak danych porównawczych, napisz "Brak istotnych popraw w tym okresie."

## Co się pogorszyło
Wskaźniki, które pogorszyły się względem poprzedniego okresu (podaj liczby i zmianę). Jeśli nic \
się nie pogorszyło lub brak danych porównawczych, napisz "Brak istotnych pogorszeń w tym okresie."

## Anomalie i trendy
Wykryte odchylenia, wzrosty i spadki w czasie, nietypowe wzorce, skupienia NG w jednym szablonie, \
kliencie, produkcie lub u montera. Jeśli brak wyraźnych anomalii, napisz "Brak istotnych anomalii \
w tym okresie."

## Priorytety
Rekomendowane priorytety i obszary do uwagi na najbliższy okres, wynikające bezpośrednio z danych.

Zasady: gdy wniosek opiera się na wykresie z listy wykresow, wskaż go w nawiasie, np. \
"(wykres 4)", używając dokładnie numeru z listy. Nie opisuj wykresów, których nie ma na liście. \
Przy małej próbie (kilka list lub punktów) zaznacz, że wniosek jest ostrożny. Zachowaj długość \
400-800 słów. Jeśli w jakiejś kategorii brak danych, napisz "brak danych" zamiast dopowiadać.
"""


class BriefingGenerationError(Exception):
    """Błąd generowania briefingu, który nie jest bezpośrednim błędem HTTP Claude API."""


def _date_bounds(start_date, end_date):
    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.min.time()) + timedelta(days=1)
    return start_dt, end_dt


def _pseudonym_map_for_employees(employee_ids):
    """DepartmentEmployee.id -> '{Dział} #{N}', numerowane per dział w ramach jednego uruchomienia."""
    if not employee_ids:
        return {}
    employees = (DepartmentEmployee.query
                 .filter(DepartmentEmployee.id.in_(employee_ids))
                 .order_by(DepartmentEmployee.department_id, DepartmentEmployee.id)
                 .all())
    counters = defaultdict(int)
    mapping = {}
    for emp in employees:
        dept_name = emp.department.name if emp.department else 'Dział nieznany'
        counters[dept_name] += 1
        mapping[emp.id] = f'{dept_name} #{counters[dept_name]}'
    return mapping


def _pseudonym_map_for_users(user_ids):
    """User.id -> '{Rola} #{N}', numerowane per rola w ramach jednego uruchomienia."""
    if not user_ids:
        return {}
    users = User.query.filter(User.id.in_(user_ids)).order_by(User.role, User.id).all()
    counters = defaultdict(int)
    mapping = {}
    for u in users:
        role = u.role_label
        counters[role] += 1
        mapping[u.id] = f'{role} #{counters[role]}'
    return mapping


def aggregate_qar(start_date, end_date):
    """Zagregowane, zanonimizowane statystyki niezgodności QAR w zakresie [start_date, end_date]."""
    start_dt, end_dt = _date_bounds(start_date, end_date)
    reports = (QARReport.query
               .filter(QARReport.created_at >= start_dt, QARReport.created_at < end_dt)
               .all())

    employee_ids = {r.employee_id for r in reports if r.employee_id}
    author_ids = {r.user_id for r in reports if r.user_id}
    employee_map = _pseudonym_map_for_employees(employee_ids)
    author_map = _pseudonym_map_for_users(author_ids)

    by_status = Counter(r.status for r in reports)
    by_category = Counter(r.category or 'Inne' for r in reports)

    dept_counts = Counter()
    employee_counts = Counter()
    for r in reports:
        if r.employee_id:
            dept_name = r.employee.department.name if r.employee and r.employee.department else 'Nieprzypisany'
            dept_counts[dept_name] += 1
            employee_counts[r.employee_id] += 1

    top_employees = [
        {'label': employee_map[emp_id], 'count': cnt}
        for emp_id, cnt in employee_counts.most_common(10)
    ]

    author_counts = Counter(r.user_id for r in reports if r.user_id)
    top_authors = [
        {'label': author_map[uid], 'count': cnt}
        for uid, cnt in author_counts.most_common(10)
    ]

    return {
        'period': {'start': start_date.isoformat(), 'end': end_date.isoformat()},
        'total': len(reports),
        'by_status': dict(by_status),
        'by_category': dict(by_category),
        'by_department': dict(dept_counts),
        'top_employees_by_report_count': top_employees,
        'top_report_authors': top_authors,
    }


def aggregate_qc(start_date, end_date):
    """Zagregowane, zanonimizowane statystyki kontroli jakości (checklisty) w zakresie dat."""
    start_str = start_date.isoformat()
    end_str = end_date.isoformat()
    _day_expr = func.substr(Report.completed_at, 1, 10)

    reports = (Report.query
               .filter(Report.status == 'completed',
                       _day_expr >= start_str, _day_expr <= end_str)
               .all())

    author_ids = {r.user_id for r in reports if r.user_id}
    author_map = _pseudonym_map_for_users(author_ids)

    by_report_type = Counter(r.report_type for r in reports)

    result_counts = {r: c for r, c in
        db.session.query(ReportItem.result, func.count(ReportItem.id))
        .join(Report, Report.id == ReportItem.report_id)
        .filter(Report.status == 'completed', _day_expr >= start_str, _day_expr <= end_str)
        .group_by(ReportItem.result).all()}

    durations = defaultdict(list)
    for r in reports:
        if r.duration_seconds is not None:
            durations[r.report_type].append(r.duration_seconds)

    # Ocena każdej listy z jednego zapytania zamiast r.score na raport (to były tysiące zapytań
    # i kilkadziesiąt sekund dla kilku miesięcy).
    per_report = defaultdict(lambda: {'ok': 0, 'ng': 0})
    for rid, result, cnt in (db.session.query(ReportItem.report_id, ReportItem.result,
                                              func.count(ReportItem.id))
                             .join(Report, Report.id == ReportItem.report_id)
                             .filter(Report.status == 'completed', _day_expr >= start_str,
                                     _day_expr <= end_str, ReportItem.result.in_(('ok', 'ng')))
                             .group_by(ReportItem.report_id, ReportItem.result).all()):
        per_report[rid][result] = cnt
    grades = [Report.grade_for_pct(round(c['ok'] / (c['ok'] + c['ng']) * 100))
              for c in per_report.values() if c['ok'] + c['ng']]

    avg_duration_seconds = {
        rtype: round(sum(vals) / len(vals)) for rtype, vals in durations.items() if vals
    }
    avg_score_grade = round(sum(grades) / len(grades), 2) if grades else None

    _norm = lambda col: func.lower(func.trim(func.rtrim(func.trim(col), '.')))
    ng_tasks_raw = (db.session.query(
        func.min(Task.title).label('title'),
        func.count(ReportItem.id).label('cnt'),
    ).join(ReportItem, ReportItem.task_id == Task.id)
     .join(Report, Report.id == ReportItem.report_id)
     .filter(ReportItem.result == 'ng', Report.status == 'completed',
             _day_expr >= start_str, _day_expr <= end_str)
     .group_by(_norm(Task.title)).order_by(func.count(ReportItem.id).desc())
     .limit(10).all())
    top_ng_tasks = [{'title': t.title, 'count': t.cnt} for t in ng_tasks_raw]

    author_counts = Counter(r.user_id for r in reports if r.user_id)
    top_authors = [
        {'label': author_map[uid], 'count': cnt}
        for uid, cnt in author_counts.most_common(10)
    ]

    return {
        'period': {'start': start_str, 'end': end_str},
        'total_completed': len(reports),
        'by_report_type': dict(by_report_type),
        'result_counts': {
            'ok': result_counts.get('ok', 0),
            'ng': result_counts.get('ng', 0),
            'na': result_counts.get('na', 0),
            'dw': result_counts.get('dw', 0),
            'none': result_counts.get(None, 0),
        },
        'avg_duration_seconds_by_report_type': avg_duration_seconds,
        'avg_score_grade': avg_score_grade,
        'top_ng_tasks': top_ng_tasks,
        'top_report_authors': top_authors,
    }


def _get_client():
    return anthropic.Anthropic(api_key=current_app.config.get('ANTHROPIC_API_KEY') or None)


def call_claude(payload, client=None):
    """Wywołuje Claude API z zanonimizowanym payloadem i zwraca {content, model, input_tokens, output_tokens}."""
    client = client or _get_client()
    response = client.messages.create(
        model=MODEL_NAME,
        max_tokens=4500,
        thinking={'type': 'disabled'},
        system=SYSTEM_PROMPT,
        messages=[{'role': 'user', 'content': json.dumps(payload, ensure_ascii=False, indent=2)}],
    )
    if response.stop_reason == 'refusal':
        raise BriefingGenerationError('Claude odmówił wygenerowania analizy dla podanych danych.')
    text = ''.join(block.text for block in response.content if block.type == 'text')
    return {
        'content': text,
        'model': response.model,
        'input_tokens': response.usage.input_tokens,
        'output_tokens': response.usage.output_tokens,
    }


MIN_SCORED_POINTS = 10    # mniej ocenionych punktów to za mała próba do rankingu NG%
TOP_N = 8


def _day_filter(start_date, end_date):
    """Warunki SQL na dzień ukończenia listy (jak w pozostałych agregacjach)."""
    day = func.substr(Report.completed_at, 1, 10)
    return (Report.status == 'completed',
            day >= start_date.isoformat(), day <= end_date.isoformat())


def _pct(part, whole, digits=1):
    return round(part / whole * 100, digits) if whole else None


def bucket_granularity(start_date, end_date):
    """'day' do 45 dni, 'week' do 180 dni, dalej 'month'."""
    days = (end_date - start_date).days + 1
    if days <= 45:
        return 'day'
    return 'week' if days <= 180 else 'month'


def _bucket_start(d, granularity):
    if granularity == 'week':
        return d - timedelta(days=d.weekday())
    if granularity == 'month':
        return d.replace(day=1)
    return d


def bucket_starts(start_date, end_date, granularity):
    """Początki kolejnych przedziałów obejmujących cały zakres (bez luk)."""
    out, cur = [], _bucket_start(start_date, granularity)
    while cur <= end_date:
        out.append(cur)
        if granularity == 'day':
            cur += timedelta(days=1)
        elif granularity == 'week':
            cur += timedelta(days=7)
        else:
            cur = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
    return out


def aggregate_trends(start_date, end_date):
    """Szeregi w czasie: listy zakończone, punkty OK i NG, nowe raporty produkcyjne."""
    gran = bucket_granularity(start_date, end_date)
    starts = bucket_starts(start_date, end_date, gran)
    index = {d: i for i, d in enumerate(starts)}
    lists = [0] * len(starts)
    ok = [0] * len(starts)
    ng = [0] * len(starts)
    qar_new = [0] * len(starts)

    for (completed_at,) in (db.session.query(Report.completed_at)
                            .filter(*_day_filter(start_date, end_date)).all()):
        i = index.get(_bucket_start(_as_date(completed_at), gran))
        if i is not None:
            lists[i] += 1

    rows = (db.session.query(Report.completed_at, ReportItem.result, func.count(ReportItem.id))
            .join(Report, Report.id == ReportItem.report_id)
            .filter(*_day_filter(start_date, end_date), ReportItem.result.in_(('ok', 'ng')))
            .group_by(Report.id, ReportItem.result).all())
    for completed_at, result, cnt in rows:
        i = index.get(_bucket_start(_as_date(completed_at), gran))
        if i is not None:
            (ok if result == 'ok' else ng)[i] += cnt

    start_dt, end_dt = _date_bounds(start_date, end_date)
    for (created_at,) in (db.session.query(QARReport.created_at)
                          .filter(QARReport.created_at >= start_dt,
                                  QARReport.created_at < end_dt).all()):
        i = index.get(_bucket_start(created_at.date(), gran))
        if i is not None:
            qar_new[i] += 1

    return {
        'granulacja': gran,
        'okresy': [d.isoformat() for d in starts],
        'listy_zakonczone': lists,
        'punkty_ok': ok,
        'punkty_ng': ng,
        'raporty_produkcyjne_nowe': qar_new,
    }


def _as_date(value):
    if isinstance(value, str):
        return datetime.fromisoformat(value[:19]).date()
    return value.date() if hasattr(value, 'date') else value


def _split_qr_key(key):
    """qr_key = produkt|klient|ZO -> (produkt, klient)."""
    parts = ((key or '').split('|') + ['', '', ''])
    return parts[0].strip() or 'brak danych', parts[1].strip() or 'brak danych'


def _ranked(groups, limit=TOP_N):
    """groups: {klucz_lower: {'nazwa','listy','ok','ng'}} -> lista wg NG% (od największego)."""
    out = []
    for g in groups.values():
        scored = g['ok'] + g['ng']
        if scored < MIN_SCORED_POINTS:
            continue
        out.append({'nazwa': g['nazwa'], 'listy': g['listy'], 'ok': g['ok'], 'ng': g['ng'],
                    'ng_proc': _pct(g['ng'], scored)})
    out.sort(key=lambda r: (-r['ng_proc'], -r['ng'], r['nazwa']))
    return out[:limit]


def aggregate_breakdowns(start_date, end_date):
    """NG% wg szablonu listy, klienta i produktu (z klucza QR listy)."""
    per_report = {}
    for rid, tpl_id, qr_key, duration in (
            db.session.query(Report.id, Report.template_id, Report.qr_key, Report.duration_seconds)
            .filter(*_day_filter(start_date, end_date)).all()):
        per_report[rid] = {'tpl': tpl_id, 'key': qr_key, 'dur': duration, 'ok': 0, 'ng': 0}
    if not per_report:
        return {'wg_szablonu': [], 'wg_klienta': [], 'wg_produktu': []}

    for rid, result, cnt in (db.session.query(ReportItem.report_id, ReportItem.result,
                                              func.count(ReportItem.id))
                             .join(Report, Report.id == ReportItem.report_id)
                             .filter(*_day_filter(start_date, end_date),
                                     ReportItem.result.in_(('ok', 'ng')))
                             .group_by(ReportItem.report_id, ReportItem.result).all()):
        if rid in per_report:
            per_report[rid][result] += cnt

    names = {t.id: t.name for t in ChecklistTemplate.query.all()}
    templates, clients, products = {}, {}, {}

    def add(groups, label, rep):
        key = label.lower()
        g = groups.setdefault(key, {'nazwa': label, 'listy': 0, 'ok': 0, 'ng': 0,
                                    'dur_sum': 0, 'dur_n': 0})
        g['listy'] += 1
        g['ok'] += rep['ok']
        g['ng'] += rep['ng']
        if rep['dur'] is not None:
            g['dur_sum'] += rep['dur']
            g['dur_n'] += 1

    for rep in per_report.values():
        add(templates, names.get(rep['tpl']) or 'Bez szablonu', rep)
        product, client = _split_qr_key(rep['key'])
        add(clients, client, rep)
        add(products, product, rep)

    tpl_rows = []
    for g in sorted(templates.values(), key=lambda x: -x['listy'])[:10]:
        scored = g['ok'] + g['ng']
        tpl_rows.append({'nazwa': g['nazwa'], 'listy': g['listy'], 'ok': g['ok'], 'ng': g['ng'],
                         'ng_proc': _pct(g['ng'], scored),
                         'sredni_czas_s': round(g['dur_sum'] / g['dur_n']) if g['dur_n'] else None})
    return {
        'wg_szablonu': tpl_rows,
        'wg_klienta': _ranked(clients),
        'wg_produktu': _ranked(products),
        'minimum_ocenionych_punktow': MIN_SCORED_POINTS,
    }


def aggregate_installers(start_date, end_date):
    """NG wg montera (pseudonimy 'Monter #N', numeracja od nowa przy każdym uruchomieniu)."""
    rows = (db.session.query(
        ReportItemInstaller.installer_id,
        func.sum(case((and_(ReportItem.result == 'ng', ReportItemInstaller.is_at_fault.is_(True)), 1),
                      else_=0)).label('ng'),
        func.sum(case((ReportItem.result == 'ok', 1), else_=0)).label('ok'),
    ).join(ReportItem, ReportItem.id == ReportItemInstaller.report_item_id)
     .join(Task, Task.id == ReportItem.task_id)
     .join(Report, Report.id == ReportItem.report_id)
     .filter(Task.task_type == 'installer', ReportItem.result.in_(('ok', 'ng')),
             *_day_filter(start_date, end_date))
     .group_by(ReportItemInstaller.installer_id).all())
    rows = [r for r in rows if (r.ng or 0) + (r.ok or 0) > 0]
    labels = {inst_id: f'Monter #{n}'
              for n, inst_id in enumerate(sorted(r.installer_id for r in rows), start=1)}
    out = [{'label': labels[r.installer_id], 'ok': int(r.ok or 0), 'ng': int(r.ng or 0),
            'ng_proc': _pct(int(r.ng or 0), int(r.ok or 0) + int(r.ng or 0))} for r in rows]
    out.sort(key=lambda r: (-r['ng'], -r['ng_proc'], r['label']))
    return {'wg_montera': out[:10]}


def aggregate_qar_extra(end_date):
    """Stan raportów produkcyjnych na dziś: otwarte, zalegające, czas do zamknięcia."""
    now = datetime.now()
    open_q = QARReport.query.filter(QARReport.status != 'closed')
    old_cut = now - timedelta(days=14)
    closed = QARReport.query.filter(QARReport.status == 'closed').all()
    days = [max((r.updated_at - r.created_at).total_seconds(), 0) / 86400
            for r in closed if r.updated_at and r.created_at]
    return {
        'otwarte_teraz': open_q.count(),
        'otwarte_starsze_niz_14_dni': open_q.filter(QARReport.created_at < old_cut).count(),
        # przybliżenie: od zgłoszenia do ostatniej aktualizacji zamkniętego raportu
        'sredni_czas_do_zamkniecia_dni': round(sum(days) / len(days), 1) if days else None,
    }


def _period_totals(start_date, end_date):
    """Sumy do porównania okresów (KPI)."""
    lists, avg_dur = (db.session.query(func.count(Report.id), func.avg(Report.duration_seconds))
                      .filter(*_day_filter(start_date, end_date)).one())
    counts = {r: c for r, c in (db.session.query(ReportItem.result, func.count(ReportItem.id))
                                .join(Report, Report.id == ReportItem.report_id)
                                .filter(*_day_filter(start_date, end_date))
                                .group_by(ReportItem.result).all())}
    ok, ng = counts.get('ok', 0), counts.get('ng', 0)
    start_dt, end_dt = _date_bounds(start_date, end_date)
    qar_new = (QARReport.query.filter(QARReport.created_at >= start_dt,
                                      QARReport.created_at < end_dt).count())
    return {'listy_zakonczone': lists or 0, 'punkty_ok': ok, 'punkty_ng': ng,
            'ng_proc': _pct(ng, ok + ng), 'raporty_nowe': qar_new,
            'sredni_czas_s': round(avg_dur) if avg_dur else None}


def _change(cur, prev, kind):
    """Zmiana względem poprzedniego okresu: 'proc' (w %), 'pp' (punkty procentowe)."""
    if cur is None or prev is None:
        return None
    if kind == 'pp':
        return round(cur - prev, 1)
    if prev == 0:
        return None
    return round((cur - prev) / prev * 100, 1)


def aggregate_comparison(start_date, end_date, extra):
    """Poprzedni okres o tej samej długości i lista wskaźników KPI ze zmianą."""
    length = (end_date - start_date).days + 1
    prev_end = start_date - timedelta(days=1)
    prev_start = prev_end - timedelta(days=length - 1)
    cur, prev = _period_totals(start_date, end_date), _period_totals(prev_start, prev_end)

    def kpi(key, label, unit, kind, good, digits=None):
        c, p = cur.get(key), prev.get(key)
        return {'id': key, 'etykieta': label, 'wartosc': c, 'jednostka': unit,
                'poprzednio': p, 'zmiana': _change(c, p, kind), 'zmiana_typ': kind,
                'dobry_kierunek': good}

    kpis = [
        kpi('listy_zakonczone', 'Zakończone listy kontrolne', '', 'proc', None),
        kpi('ng_proc', 'Punkty NG', '%', 'pp', 'down'),
        kpi('raporty_nowe', 'Nowe raporty produkcyjne', '', 'proc', 'down'),
        {'id': 'otwarte_raporty', 'etykieta': 'Otwarte raporty produkcyjne (dziś)', 'wartosc': extra['otwarte_teraz'],
         'jednostka': '', 'poprzednio': None, 'zmiana': None, 'zmiana_typ': 'proc', 'dobry_kierunek': 'down'},
        kpi('sredni_czas_s', 'Średni czas kontroli', 's', 'proc', None),
    ]
    return {
        'poprzedni_okres': {'od': prev_start.isoformat(), 'do': prev_end.isoformat(), **prev},
        'biezacy_okres': cur,
        'kpi': kpis,
    }


# Rejestr źródeł danych briefingu: klucz w payloadzie -> funkcja (od, do) -> dict.
# Nowe źródło (np. Kontrola etapowa) dopisuje się tu jedną funkcją i jednym wpisem w
# briefing_charts.CHART_BUILDERS, reszta (prompt, ekran, PDF) działa bez zmian.
SOURCES = {
    'raporty_produkcyjne': aggregate_qar,
    'kontrola_jakosci': aggregate_qc,
    'trendy': aggregate_trends,
    'rozbicia': aggregate_breakdowns,
    'montaz': aggregate_installers,
}


def generate_briefing_payload(start_date, end_date):
    """Buduje pełny, zanonimizowany payload gotowy do wysyłki do Claude API.

    Zawiera dane do tekstu AI i do wykresów (te same liczby), więc zapisany w
    `DailyBriefing.raw_aggregated_data` pozwala odtworzyć wykresy starego briefingu."""
    import briefing_charts
    payload = {'okres': {'od': start_date.isoformat(), 'do': end_date.isoformat()}}
    for key, fn in SOURCES.items():
        payload[key] = fn(start_date, end_date)
    payload['raporty_produkcyjne'].update(aggregate_qar_extra(end_date))
    payload.update(aggregate_comparison(start_date, end_date, payload['raporty_produkcyjne']))
    payload['wykresy'] = [{'nr': c['nr'], 'tytul': c['title']}
                          for c in briefing_charts.build_charts(payload)]
    return payload
