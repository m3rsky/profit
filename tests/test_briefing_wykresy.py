"""Testy wykresów, wskaźników i rozszerzonych danych Porannego Briefingu."""
import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

import briefing_charts
import briefing_service
import pdf_generator
from app import app as flask_app, db
from models import (Category, ChecklistTemplate, DailyBriefing, Installer, Report, ReportItem,
                    ReportItemInstaller, Task, User)
from test_app import login, logout, _csrf
from test_briefing import briefing_fixtures, QC_START, QC_END  # noqa: F401  (fixture)

INST_START = date(2018, 6, 1)
INST_END = date(2018, 6, 30)


@pytest.fixture(scope='module')
def installer_fixtures(app):
    """Dwóch monterów i trzy punkty typu 'installer' w czerwcu 2018 (osobny zakres dat)."""
    with app.app_context():
        oper = User.query.filter_by(username='oper').first()
        tmpl = ChecklistTemplate(name='Szablon montera', is_active=True, template_type='kontroler')
        db.session.add(tmpl)
        db.session.flush()
        cat = Category(template_id=tmpl.id, name='Kat montera', order=0)
        db.session.add(cat)
        db.session.flush()
        task = Task(category_id=cat.id, title='Zamek zamontowany', order=0, is_active=True,
                    task_type='installer')
        db.session.add(task)
        a = Installer(name='Prawdziwy Monter Anna')
        b = Installer(name='Prawdziwy Monter Bogdan')
        db.session.add_all([a, b])
        db.session.flush()
        rep = Report(user_id=oper.id, template_id=tmpl.id, title='Montaż', status='completed',
                     report_type='kontroler', completed_at=datetime(2018, 6, 10), duration_seconds=100,
                     qr_key='Produkt X|Klient Y|ZO 1')
        db.session.add(rep)
        db.session.flush()
        for result, inst in (('ng', a), ('ok', a), ('ok', b)):
            item = ReportItem(report_id=rep.id, task_id=task.id, is_checked=True, result=result)
            db.session.add(item)
            db.session.flush()
            db.session.add(ReportItemInstaller(report_item_id=item.id, installer_id=inst.id,
                                               is_at_fault=True))
        db.session.commit()
        yield {'names': ['Prawdziwy Monter Anna', 'Prawdziwy Monter Bogdan']}


# ── Agregacje ────────────────────────────────────────────────────────────────

class TestTrends:
    def test_daily_series_sums(self, app, briefing_fixtures):
        with app.app_context():
            t = briefing_service.aggregate_trends(QC_START, QC_END)
            assert t['granulacja'] == 'day'
            assert len(t['okresy']) == 31
            assert sum(t['listy_zakonczone']) == 2
            assert sum(t['punkty_ok']) == 3
            assert sum(t['punkty_ng']) == 1
            assert sum(t['raporty_produkcyjne_nowe']) == 2
            i = t['okresy'].index('2019-01-16')
            assert t['listy_zakonczone'][i] == 1 and t['punkty_ng'][i] == 1

    def test_granularity_thresholds(self):
        d = date(2026, 1, 1)
        assert briefing_service.bucket_granularity(d, d + timedelta(days=44)) == 'day'
        assert briefing_service.bucket_granularity(d, d + timedelta(days=45)) == 'week'
        assert briefing_service.bucket_granularity(d, d + timedelta(days=179)) == 'week'
        assert briefing_service.bucket_granularity(d, d + timedelta(days=180)) == 'month'

    def test_week_and_month_buckets_have_no_gaps(self):
        weeks = briefing_service.bucket_starts(date(2026, 1, 7), date(2026, 2, 20), 'week')
        assert weeks[0] == date(2026, 1, 5)          # poniedziałek
        assert all((b - a).days == 7 for a, b in zip(weeks, weeks[1:]))
        months = briefing_service.bucket_starts(date(2026, 1, 20), date(2026, 5, 3), 'month')
        assert months == [date(2026, m, 1) for m in (1, 2, 3, 4, 5)]


class TestBreakdowns:
    def test_template_breakdown_and_unknown_client(self, app, briefing_fixtures):
        with app.app_context():
            r = briefing_service.aggregate_breakdowns(QC_START, QC_END)
            tpl = {x['nazwa']: x for x in r['wg_szablonu']}['Briefing szablon']
            assert (tpl['listy'], tpl['ok'], tpl['ng'], tpl['ng_proc']) == (2, 3, 1, 25.0)
            assert tpl['sredni_czas_s'] == 160
            # za mało ocenionych punktów (4 < 10), więc rankingi klienta i produktu są puste
            assert r['wg_klienta'] == [] and r['wg_produktu'] == []

    def test_client_and_product_from_qr_key_with_enough_points(self, app, installer_fixtures):
        with app.app_context():
            r = briefing_service.aggregate_breakdowns(INST_START, INST_END)
            assert r['wg_klienta'] == []          # 3 punkty to za mało
        with app.app_context():
            old = briefing_service.MIN_SCORED_POINTS
            briefing_service.MIN_SCORED_POINTS = 3
            try:
                r = briefing_service.aggregate_breakdowns(INST_START, INST_END)
            finally:
                briefing_service.MIN_SCORED_POINTS = old
            assert r['wg_klienta'][0]['nazwa'] == 'Klient Y'
            assert r['wg_produktu'][0]['nazwa'] == 'Produkt X'
            assert r['wg_klienta'][0]['ng_proc'] == 33.3

    def test_installers_are_pseudonymized(self, app, installer_fixtures):
        with app.app_context():
            r = briefing_service.aggregate_installers(INST_START, INST_END)
            labels = {x['label'] for x in r['wg_montera']}
            assert labels == {'Monter #1', 'Monter #2'}
            dumped = json.dumps(r, ensure_ascii=False)
            for name in installer_fixtures['names']:
                assert name not in dumped
            top = r['wg_montera'][0]
            assert (top['ok'], top['ng'], top['ng_proc']) == (1, 1, 50.0)


class TestComparison:
    def test_previous_period_has_same_length(self, app, briefing_fixtures):
        with app.app_context():
            extra = briefing_service.aggregate_qar_extra(QC_END)
            c = briefing_service.aggregate_comparison(QC_START, QC_END, extra)
            prev = c['poprzedni_okres']
            assert prev['do'] == '2018-12-31' and prev['od'] == '2018-12-01'
            kpi = {k['id']: k for k in c['kpi']}
            assert kpi['listy_zakonczone']['wartosc'] == 2
            # poprzedni okres bez list: zmiana % nie do policzenia
            assert kpi['listy_zakonczone']['zmiana'] is None
            assert kpi['ng_proc']['wartosc'] == 25.0

    def test_change_helpers(self):
        assert briefing_service._change(110, 100, 'proc') == 10.0
        assert briefing_service._change(5, 0, 'proc') is None
        assert briefing_service._change(4.4, 3.1, 'pp') == 1.3
        assert briefing_service._change(None, 3, 'proc') is None


class TestPayloadAndSources:
    def test_payload_has_all_sections_and_chart_index(self, app, briefing_fixtures):
        with app.app_context():
            p = briefing_service.generate_briefing_payload(QC_START, QC_END)
            for key in ('raporty_produkcyjne', 'kontrola_jakosci', 'trendy', 'rozbicia', 'montaz',
                        'kpi', 'poprzedni_okres', 'wykresy'):
                assert key in p
            assert 'otwarte_teraz' in p['raporty_produkcyjne']
            assert [w['nr'] for w in p['wykresy']] == list(range(1, len(p['wykresy']) + 1))

    def test_no_real_names_in_extended_payload(self, app, briefing_fixtures, installer_fixtures):
        with app.app_context():
            p = briefing_service.generate_briefing_payload(date(2018, 1, 1), date(2019, 12, 31))
            dumped = json.dumps(p, ensure_ascii=False)
            for name in installer_fixtures['names'] + [briefing_fixtures['employee_name'],
                                                       briefing_fixtures['oper_username']]:
                assert name not in dumped

    def test_new_source_is_added_to_payload(self, app, briefing_fixtures, monkeypatch):
        """Rejestr źródeł: nowe źródło (np. Kontrola etapowa) trafia do payloadu bez zmian w kodzie."""
        monkeypatch.setitem(briefing_service.SOURCES, 'kontrola_etapowa',
                            lambda s, e: {'kontrole': 7})
        with app.app_context():
            p = briefing_service.generate_briefing_payload(QC_START, QC_END)
            assert p['kontrola_etapowa'] == {'kontrole': 7}

    def test_new_chart_builder_gets_numbered(self, monkeypatch):
        extra = lambda payload: briefing_charts._chart(
            'etapowa', 'Kontrola etapowa', 'bar', ['a'],
            [briefing_charts._series('x', 'primary', [1])], {'headers': ['a', 'b'], 'rows': [['a', '1']]})
        monkeypatch.setattr(briefing_charts, 'CHART_BUILDERS',
                            briefing_charts.CHART_BUILDERS + [extra])
        charts = briefing_charts.build_charts({'okres': {}})
        assert [c['id'] for c in charts] == ['etapowa'] and charts[0]['nr'] == 1


# ── Wykresy i wskaźniki ──────────────────────────────────────────────────────

@pytest.fixture
def sample_payload(app, briefing_fixtures):
    with app.app_context():
        return briefing_service.generate_briefing_payload(QC_START, QC_END)


class TestCharts:
    def test_charts_are_numbered_and_complete(self, sample_payload):
        charts = briefing_charts.build_charts(sample_payload)
        assert [c['nr'] for c in charts] == list(range(1, len(charts) + 1))
        ids = [c['id'] for c in charts]
        assert len(ids) == len(set(ids))
        for expected in ('listy_w_czasie', 'ng_w_czasie', 'pareto_ng', 'szablony_ng', 'rp_kategorie'):
            assert expected in ids
        for c in charts:
            assert c['kind'] in ('bar', 'hbar', 'line')
            assert len(c['labels']) == len(c['series'][0]['values'])
            assert c['table']['headers'] and c['table']['rows']
            assert all(len(r) == len(c['table']['headers']) for r in c['table']['rows'])

    def test_logo_palette_is_used(self, sample_payload):
        colors_used = {c['series'][0]['color'] for c in briefing_charts.build_charts(sample_payload)}
        assert briefing_charts.COLORS['primary'] in colors_used
        assert colors_used <= set(briefing_charts.COLORS.values())

    def test_old_payload_without_new_keys_does_not_crash(self):
        old = {'okres': {'od': '2019-01-01', 'do': '2019-01-31'},
               'raporty_produkcyjne': {'total': 2, 'by_status': {'open': 1, 'closed': 1},
                                       'by_category': {'Spawanie': 2}, 'by_department': {}},
               'kontrola_jakosci': {'result_counts': {'ng': 1}, 'top_ng_tasks': [{'title': 'X', 'count': 1}]}}
        ids = [c['id'] for c in briefing_charts.build_charts(old)]
        assert 'pareto_ng' in ids and 'rp_kategorie' in ids and 'listy_w_czasie' not in ids
        assert briefing_charts.build_kpis(old) == []
        assert briefing_charts.build_charts({}) == []

    def test_pareto_shares(self):
        payload = {'kontrola_jakosci': {'result_counts': {'ng': 10},
                                         'top_ng_tasks': [{'title': 'A', 'count': 6}, {'title': 'B', 'count': 4}]}}
        chart = briefing_charts.chart_pareto_ng(payload)
        assert chart['table']['rows'][0][3:] == ['60,0 %', '60,0 %']
        assert chart['table']['rows'][1][3:] == ['40,0 %', '100,0 %']

    def test_number_formats(self):
        assert briefing_charts.fmt_num(1234.5, 1) == '1 234,5'
        assert briefing_charts.fmt_pct(3.14159) == '3,1 %'
        assert briefing_charts.fmt_duration(3900) == '1 h 5 min'
        assert briefing_charts.fmt_duration(30) == '< 1 min'
        assert briefing_charts.fmt_num(None) == '-'

    def test_kpi_tone_depends_on_direction(self):
        def tone(change, good):
            kpi = {'id': 'x', 'etykieta': 'X', 'wartosc': 5, 'jednostka': '%', 'poprzednio': 4,
                   'zmiana': change, 'zmiana_typ': 'pp', 'dobry_kierunek': good}
            return briefing_charts.build_kpis({'kpi': [kpi]})[0]
        assert tone(1.3, 'down')['tone'] == 'bad'
        assert tone(-1.3, 'down')['tone'] == 'good'
        assert tone(1.3, None)['tone'] == 'neutral'
        assert tone(None, 'down')['change'] == 'brak porównania'
        assert tone(1.3, 'down')['change'] == '+1,3 p.p.'


# ── Ekran i PDF ──────────────────────────────────────────────────────────────

def _fake_briefing(payload, content='## Podsumowanie\nZażółć gęślą jaźń (wykres 1).'):
    return SimpleNamespace(
        start_date=date(2019, 1, 1), end_date=date(2019, 1, 31), generated_at=datetime(2019, 2, 1, 8),
        generated_by=SimpleNamespace(username='admin'), model_used='claude-sonnet-5', content=content,
        raw_aggregated_data=json.dumps(payload, ensure_ascii=False) if payload is not None else None)


class TestPdf:
    def _text(self, data):
        import fitz
        doc = fitz.open(stream=data, filetype='pdf')
        return doc, '\n'.join(p.get_text() for p in doc)

    def test_pdf_contains_kpis_charts_and_tables(self, sample_payload):
        data = pdf_generator.build_briefing_pdf_bytes(_fake_briefing(sample_payload))
        doc, text = self._text(data)
        assert data[:4] == b'%PDF'
        assert 'Wykresy i dane' in text
        assert 'Wykres 1.' in text and 'Zakończone listy kontrolne w czasie' in text
        assert 'Zażółć gęślą jaźń' in text
        assert 'Najczęstsze punkty NG (Pareto)' in text
        assert 'Zakończone listy kontrolne' in text      # kafelek KPI

    def test_pdf_charts_use_logo_colors(self, sample_payload):
        import fitz
        data = pdf_generator.build_briefing_pdf_bytes(_fake_briefing(sample_payload))
        doc = fitz.open(stream=data, filetype='pdf')
        fills = set()
        for page in doc:
            for d in page.get_drawings():
                if d.get('fill'):
                    fills.add(tuple(round(c, 2) for c in d['fill']))
        navy = tuple(round(c / 255, 2) for c in (0x1a, 0x52, 0x76))
        red = tuple(round(c / 255, 2) for c in (0xB3, 0x26, 0x1E))
        assert navy in fills and red in fills

    def test_old_briefing_without_raw_data_still_renders(self):
        data = pdf_generator.build_briefing_pdf_bytes(_fake_briefing(None))
        assert data[:4] == b'%PDF'
        _, text = self._text(data)
        assert 'Wykresy i dane' not in text

    def test_corrupt_raw_data_does_not_break_pdf(self):
        b = _fake_briefing({})
        b.raw_aggregated_data = '{niepoprawny json'
        assert pdf_generator.build_briefing_pdf_bytes(b)[:4] == b'%PDF'

    def test_long_range_weekly_chart_renders(self, app, briefing_fixtures):
        with app.app_context():
            payload = briefing_service.generate_briefing_payload(date(2018, 7, 1), date(2019, 3, 31))
        assert payload['trendy']['granulacja'] == 'month'
        assert pdf_generator.build_briefing_pdf_bytes(_fake_briefing(payload))[:4] == b'%PDF'


class TestScreenData:
    def test_detail_returns_kpis_and_charts(self, client, app, briefing_fixtures, sample_payload):
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=QC_START, end_date=QC_END, generated_by_user_id=admin.id,
                              model_used='claude-sonnet-5', content='## Co się poprawiło\nTak.',
                              raw_aggregated_data=json.dumps(sample_payload, ensure_ascii=False))
            db.session.add(b)
            db.session.commit()
            bid = b.id
        login(client, 'admin', 'Admin1234!')
        data = client.get(f'/admin/briefing/{bid}').get_json()['briefing']
        logout(client)
        assert data['kpis'] and data['charts']
        assert data['charts'][0]['nr'] == 1
        assert 'briefing-section--ok' in data['content_html']

    def test_pogorszylo_section_uses_bad_tone(self, client, app, briefing_fixtures):
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=QC_START, end_date=QC_END, generated_by_user_id=admin.id,
                              model_used='m', content='## Co się pogorszyło\nTak.')
            db.session.add(b)
            db.session.commit()
            bid = b.id
        login(client, 'admin', 'Admin1234!')
        data = client.get(f'/admin/briefing/{bid}').get_json()['briefing']
        logout(client)
        assert 'briefing-section--bad' in data['content_html']
        assert data['kpis'] == [] and data['charts'] == []     # stary wpis bez danych

    def test_generate_stores_chart_data_and_prompt_lists_charts(self, client, app, briefing_fixtures,
                                                                monkeypatch):
        seen = {}

        def fake(payload, client=None):
            seen['payload'] = payload
            return {'content': '## Podsumowanie\nOK.', 'model': 'claude-sonnet-5',
                    'input_tokens': 1, 'output_tokens': 1}
        monkeypatch.setattr(briefing_service, 'call_claude', fake)
        flask_app.config['ANTHROPIC_API_KEY'] = 'test-key'
        login(client, 'admin', 'Admin1234!')
        resp = client.post('/admin/briefing/generate',
                           data={'start_date': '2019-01-01', 'end_date': '2019-01-31'},
                           headers={'X-CSRF-Token': _csrf(client)})
        logout(client)
        body = resp.get_json()['briefing']
        assert body['charts'] and body['kpis']
        assert [w['nr'] for w in seen['payload']['wykresy']] == [c['nr'] for c in body['charts']]
        with app.app_context():
            stored = json.loads(db.session.get(DailyBriefing, body['id']).raw_aggregated_data)
            assert stored['trendy']['granulacja'] == 'day'

    def test_system_prompt_defines_five_sections(self):
        for title in ('Podsumowanie', 'Co się poprawiło', 'Co się pogorszyło', 'Anomalie i trendy',
                      'Priorytety'):
            assert f'## {title}' in briefing_service.SYSTEM_PROMPT
        assert 'wykres' in briefing_service.SYSTEM_PROMPT


class TestScreenMarkup:
    def test_stats_page_has_chart_renderer(self, client, briefing_fixtures):
        login(client, 'admin', 'Admin1234!')
        html = client.get('/admin/stats').get_data(as_text=True)
        logout(client)
        assert 'drawBriefingCharts' in html and 'chartBlockHtml' in html
        assert 'vendor/chartjs/chart.umd.js' in html


# ── Generowanie w tle (serwer przerywa żądania po ok. 30 s) ──────────────────

class TestAsyncGeneration:
    def _login(self, client):
        login(client, 'admin', 'Admin1234!')
        return _csrf(client)

    def test_post_returns_immediately_and_job_finishes_later(self, client, app, briefing_fixtures,
                                                             monkeypatch):
        import app as app_module
        started = []

        class FakeThread:
            def __init__(self, target, args, daemon):
                self.target, self.args = target, args

            def start(self):
                started.append(self)

        monkeypatch.setattr(app_module.threading, 'Thread', FakeThread)
        monkeypatch.setitem(flask_app.config, 'TESTING', False)
        flask_app.config['ANTHROPIC_API_KEY'] = 'test-key'
        monkeypatch.setattr(briefing_service, 'call_claude', lambda payload, client=None: {
            'content': '## Podsumowanie\nGotowe.', 'model': 'claude-sonnet-5',
            'input_tokens': 3, 'output_tokens': 2})
        token = self._login(client)
        resp = client.post('/admin/briefing/generate',
                           data={'start_date': '2019-01-01', 'end_date': '2019-01-31'},
                           headers={'X-CSRF-Token': token})
        assert resp.status_code == 202
        body = resp.get_json()
        assert body['pending'] is True and 'briefing' not in body
        bid = body['id']
        assert len(started) == 1
        assert client.get(f'/admin/briefing/{bid}').get_json() == {'success': True, 'status': 'running'}
        # wynik pojawia się po zakończeniu zadania, bez trzymania żądania
        started[0].target(*started[0].args)
        done = client.get(f'/admin/briefing/{bid}').get_json()
        assert done['status'] == 'done' and done['briefing']['charts']
        logout(client)

    def test_job_error_is_reported_through_polling(self, client, app, briefing_fixtures, monkeypatch):
        import app as app_module

        def boom(payload, client=None):
            raise briefing_service.BriefingGenerationError('Claude odmówił.')
        monkeypatch.setattr(briefing_service, 'call_claude', boom)
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=QC_START, end_date=QC_END, generated_by_user_id=admin.id,
                              model_used='m', content='', status='running')
            db.session.add(b)
            db.session.commit()
            bid = b.id
        app_module._run_briefing_job(flask_app, bid, QC_START, QC_END)
        login(client, 'admin', 'Admin1234!')
        data = client.get(f'/admin/briefing/{bid}').get_json()
        logout(client)
        assert data == {'success': False, 'status': 'error', 'error': 'Claude odmówił.'}

    def test_unexpected_exception_gives_generic_message(self, app, briefing_fixtures, monkeypatch):
        import app as app_module
        monkeypatch.setattr(briefing_service, 'call_claude',
                            lambda payload, client=None: 1 / 0)
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=QC_START, end_date=QC_END, generated_by_user_id=admin.id,
                              model_used='m', content='', status='running')
            db.session.add(b)
            db.session.commit()
            bid = b.id
        app_module._run_briefing_job(flask_app, bid, QC_START, QC_END)
        with app.app_context():
            row = db.session.get(DailyBriefing, bid)
            assert row.status == 'error' and 'Nie udało się' in row.error_text

    def test_stale_running_briefing_becomes_error(self, client, app, briefing_fixtures):
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=QC_START, end_date=QC_END, generated_by_user_id=admin.id,
                              model_used='m', content='', status='running',
                              generated_at=datetime.utcnow() - timedelta(minutes=30))
            db.session.add(b)
            db.session.commit()
            bid = b.id
        login(client, 'admin', 'Admin1234!')
        data = client.get(f'/admin/briefing/{bid}').get_json()
        logout(client)
        assert data['status'] == 'error' and 'przerwane' in data['error']

    def test_history_lists_only_finished_briefings(self, client, app, briefing_fixtures):
        with app.app_context():
            admin = User.query.filter_by(username='admin').first()
            b = DailyBriefing(start_date=date(2001, 1, 1), end_date=date(2001, 1, 2),
                              generated_by_user_id=admin.id, model_used='m', content='',
                              status='running')
            db.session.add(b)
            db.session.commit()
            bid = b.id
        login(client, 'admin', 'Admin1234!')
        html = client.get('/admin/stats').get_data(as_text=True)
        logout(client)
        assert f'<option value="{bid}">' not in html

    def test_polling_script_present(self, client, briefing_fixtures):
        login(client, 'admin', 'Admin1234!')
        html = client.get('/admin/stats').get_data(as_text=True)
        logout(client)
        assert 'waitForBriefing' in html and 'data.pending' in html


class TestAggregationSpeed:
    def test_avg_grade_matches_per_report_score(self, app, briefing_fixtures):
        with app.app_context():
            result = briefing_service.aggregate_qc(QC_START, QC_END)
            reports = Report.query.filter(Report.status == 'completed',
                                          Report.title.in_(('Raport 1', 'Raport 2'))).all()
            expected = round(sum(r.score['grade'] for r in reports) / len(reports), 2)
            assert result['avg_score_grade'] == expected

    def test_grade_rule_boundaries(self):
        g = Report.grade_for_pct
        assert [g(100), g(99), g(86), g(85), g(71), g(70), g(51), g(50), g(31), g(30), g(0)] == \
            [6, 5, 5, 4, 4, 3, 3, 2, 2, 1, 1]

    def test_query_count_does_not_grow_with_reports(self, app, briefing_fixtures):
        """Wcześniej r.score robiło zapytanie na każdą listę (kilkadziesiąt sekund dla kilku miesięcy)."""
        from sqlalchemy import event
        count = {'n': 0}

        def counter(*a, **k):
            count['n'] += 1
        with app.app_context():
            event.listen(db.engine, 'before_cursor_execute', counter)
            try:
                briefing_service.aggregate_qc(QC_START, QC_END)
            finally:
                event.remove(db.engine, 'before_cursor_execute', counter)
        assert count['n'] <= 8        # stała liczba zapytań, niezależnie od liczby list
