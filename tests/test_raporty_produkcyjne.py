"""Raporty produkcyjne (dawniej "QAR"): nazwy, adresy, numeracja, PDF i edytor dokumentu."""
import itertools
import re
from datetime import datetime
from urllib.parse import unquote

import fitz
import pytest
from PIL import Image

from app import app as flask_app, _migrate_schema
from models import db, Alert, QARDocument, QARPhoto, QARReport, User
from qar import document
from test_app import login, _csrf


# Baza testowa jest wspólna dla całej sesji, więc każdy raport dostaje własny numer.
_NUMBERS = itertools.count(7001)


@pytest.fixture
def report(app, tmp_path):
    app.config['QAR_UPLOAD_FOLDER'] = str(tmp_path)
    author = User.query.filter_by(username='oper').first()
    item = QARReport(number=f'RP-2026-{next(_NUMBERS)}', title='Rysa na drzwiach / lewa: <pilne>', zo_number='ZO-55',
                     description='Pierwsza linia\nDruga <b>nie tag</b> & znak', status='open', user_id=author.id)
    db.session.add(item)
    db.session.flush()
    for i, color in enumerate(((200, 200, 200), (150, 150, 150))):
        name = f'qar_test{i}.jpg'
        Image.new('RGB', (800, 600), color).save(tmp_path / name)
        db.session.add(QARPhoto(report_id=item.id, filename=name, original_name=f'IMG_{i}_bardzo_dluga.jpg',
                                caption='Widok z przodu' if i == 0 else None))
    db.session.commit()
    return item


def _admin(client):
    login(client, 'admin', 'Admin1234!')
    return client


def _pdf(client, report_id):
    response = client.get(f'/raporty/{report_id}/pdf')
    assert response.status_code == 200 and response.data.startswith(b'%PDF')
    pdf = fitz.open(stream=response.data, filetype='pdf')
    return response, pdf, '\n'.join(page.get_text() for page in pdf)


def _post(client, url, payload=None):
    return client.post(url, json=payload, headers={'X-CSRF-Token': _csrf(client)})


def _save(client, report_id, payload):
    return _post(client, f'/raporty/{report_id}/dokument', payload)


def test_old_addresses_redirect(client, report):
    _admin(client)
    response = client.get(f'/qar/{report.id}/pdf?x=1')
    assert response.status_code == 308 and response.headers['Location'].endswith(f'/raporty/{report.id}/pdf?x=1')
    for old in ('/qar', '/qar/'):
        assert client.get(old).headers['Location'].endswith('/raporty/')
    assert client.get('/qar/', follow_redirects=True).status_code == 200


def test_migration_renumbers_and_is_repeatable(app, report):
    old = QARReport(number='QAR-2025-0007', title='Stary', description='x', user_id=report.user_id, status='closed')
    db.session.add_all([old, Alert(message='Nowy raport QAR-2025-0007: zgłoszenie QAR', recipient_id=report.user_id)])
    db.session.commit()
    for _ in range(2):
        _migrate_schema()
    db.session.expire_all()
    assert db.session.get(QARReport, old.id).number == 'RP-2025-0007'
    assert Alert.query.filter(Alert.message.contains('QAR')).count() == 0
    assert QARReport.query.filter(QARReport.number.like('QAR-%')).count() == 0
    assert Alert.query.filter_by(message='Nowy raport RP-2025-0007: zgłoszenie raport').count() == 1


def test_next_number_continues(app, report):
    from qar.routes import _next_qar_number
    report.number = f'RP-{datetime.now().year}-9041'
    db.session.commit()
    assert _next_qar_number() == f'RP-{datetime.now().year}-9042'


def test_pages_do_not_show_old_name(client, report):
    _admin(client)
    for url in ('/', '/raporty/', '/raporty/new', f'/raporty/{report.id}', f'/raporty/{report.id}/dokument',
                '/raporty/stats', '/raporty/categories', '/admin/zdjecia', '/admin/users/uprawnienia',
                '/admin/audit', '/kontrola/'):
        response = client.get(url, follow_redirects=True)
        if response.status_code == 404:
            continue
        html = response.get_data(as_text=True)
        visible = re.sub(r'(?s)<(script|style)\b.*?</\1>|<!--.*?-->|<[^>]+>', ' ', html)
        assert 'QAR' not in visible, url


def test_pdf_header_without_status_and_title_in_filename(client, report):
    _admin(client)
    response, pdf, text = _pdf(client, report.id)
    assert 'Raport produkcyjny' in text and report.number in text
    assert 'QAR' not in text
    for word in ('OTWARTY', 'W TOKU', 'ZAKOŃCZONY', 'Status'):
        assert word not in text
    assert 'Druga <b>nie tag</b> & znak' in text
    assert 'Widok z przodu' in text and 'IMG_1' not in text
    disposition = unquote(response.headers['Content-Disposition'])
    assert f'{report.number} Rysa na drzwiach lewa pilne.pdf' in disposition
    assert len(pdf[0].get_images()) >= 3   # logo i dwa zdjęcia


def test_polish_filename(client, report):
    _admin(client)
    report.title = 'Źle zagięta półka'
    db.session.commit()
    response = client.get(f'/raporty/{report.id}/pdf')
    assert f"filename*=UTF-8''{report.number}%20%C5%B9le%20zagi" in response.headers['Content-Disposition']


def test_very_long_description_spans_pages(client, report):
    _admin(client)
    report.description = 'Długi opis niezgodności. ' * 1200
    db.session.commit()
    _, pdf, _ = _pdf(client, report.id)
    assert pdf.page_count > 2


def test_editor_saves_only_differences_and_pdf_uses_them(client, report):
    _admin(client)
    page = client.get(f'/raporty/{report.id}/dokument').get_data(as_text=True)
    assert 'Zapisz poprawki' in page and 'Przywróć oryginał' in page
    first, second = sorted(p.id for p in report.photos.all())
    description = report.description
    response = _save(client, report.id, {
        'fields': {'title': 'Poprawiony tytuł', 'zo_number': 'ZO-55'},
        'sections': {'description': document.plain_to_rich(description),
                     'findings': '<div>Nowy <strong>wniosek</strong><script>alert(1)</script></div>'
                                 '<ul><li onclick="x()">punkt pierwszy</li></ul><img src=x onerror=y>'},
        'extra': {'heading': 'Zalecenia', 'html': '<p>Sprawdzić zawias</p>'},
        'hidden': ['author'],
        'photos': [{'id': second, 'size': 'full', 'caption': 'Zbliżenie', 'shapes': [
                        {'type': 'rect', 'color': '#d60000', 'size': 3, 'points': [[0.25, 0.25], [0.75, 0.75]]}]},
                   {'id': first, 'hidden': True, 'caption': 'Widok z przodu', 'shapes': []},
                   {'id': 999999}]})
    assert response.status_code == 200 and response.get_json()['ok']
    data = QARDocument.query.filter_by(report_id=report.id).one().payload
    assert data['fields'] == {'title': 'Poprawiony tytuł'}
    assert list(data['sections']) == ['findings']
    assert data['sections']['findings'] == '<p>Nowy <b>wniosek</b></p><ul><li>punkt pierwszy</li></ul>'
    assert [p['id'] for p in data['photos']] == [second, first]

    response, pdf, text = _pdf(client, report.id)
    for expected in ('Poprawiony tytuł', 'Zalecenia', 'Sprawdzić zawias', 'punkt pierwszy', 'Zbliżenie'):
        assert expected in text
    assert 'Widok z przodu' not in text and 'alert(1)' not in text and 'Autor' not in text
    assert 'Poprawiony tytuł.pdf' in unquote(response.headers['Content-Disposition'])
    # Raport i jego zdjęcia zostają bez zmian.
    db.session.expire_all()
    kept = db.session.get(QARReport, report.id)
    assert kept.title.startswith('Rysa') and kept.findings in (None, '')
    assert db.session.get(QARPhoto, second).caption is None

    page = client.get(f'/raporty/{report.id}/dokument').get_data(as_text=True)
    assert 'Poprawiony tytuł' in page and 'Zapisane poprawki z' in page


def test_untouched_parts_follow_report(client, report):
    _admin(client)
    _save(client, report.id, {'fields': {'title': 'Mój tytuł'}})
    report.location = 'Hala 3'
    report.description = 'Opis po zmianie'
    db.session.commit()
    _, _, text = _pdf(client, report.id)
    assert 'Mój tytuł' in text and 'Hala 3' in text and 'Opis po zmianie' in text


def test_shapes_are_drawn_on_photo(app, report, tmp_path):
    path = tmp_path / 'qar_test0.jpg'
    buf, w, h = document.render_photo(str(path), [
        {'type': 'rect', 'color': '#d60000', 'size': 3, 'points': [[0.25, 0.25], [0.75, 0.75]]},
        {'type': 'arrow', 'color': '#0057d8', 'size': 2, 'points': [[0.05, 0.05], [0.2, 0.05]]},
        {'type': 'ellipse', 'color': '#008a2e', 'size': 2, 'points': [[0.8, 0.8], [0.95, 0.95]]},
        {'type': 'pen', 'color': '#000000', 'size': 2, 'points': [[0.05, 0.9], [0.2, 0.9], [0.3, 0.95]]},
        {'type': 'text', 'color': '#ffd400', 'size': 2, 'points': [[0.4, 0.05]], 'text': 'Źle'}])
    image = Image.open(buf).convert('RGB')
    red = image.getpixel((w // 4 + 4, h // 2))
    blue = image.getpixel((int(w * 0.1), int(h * 0.05)))
    assert red[0] > 180 and red[1] < 70
    assert blue[2] > 180 and blue[0] < 80
    assert Image.open(path).getpixel((204, 300))[1] > 150   # oryginał nietknięty


@pytest.mark.parametrize('payload', [
    [], {'photos': 'x'},
    {'photos': [{'id': 0, 'shapes': 'x'}]},
])
def test_bad_payload_rejected_or_ignored(client, report, payload):
    _admin(client)
    assert _save(client, report.id, payload).status_code in (200, 400)


def test_bad_shape_rejected(client, report):
    _admin(client)
    photo = report.photos.first()
    for shapes in ([{'type': 'bomb'}], [{'type': 'rect', 'points': [['a', 0], [1, 1]]}], 'x'):
        response = _save(client, report.id, {'photos': [{'id': photo.id, 'shapes': shapes}]})
        assert response.status_code == 400 and response.get_json()['error']


def test_reset_restores_original(client, report):
    _admin(client)
    _save(client, report.id, {'fields': {'title': 'Inny'}})
    assert 'Dokument z poprawkami' in client.get(f'/raporty/{report.id}').get_data(as_text=True)
    assert _post(client, f'/raporty/{report.id}/dokument/przywroc', {}).get_json()['ok']
    assert QARDocument.query.filter_by(report_id=report.id).count() == 0
    assert 'Rysa na drzwiach' in _pdf(client, report.id)[2]


def test_deleting_report_removes_document(client, report):
    _admin(client)
    report_id = report.id
    _save(client, report_id, {'fields': {'title': 'Inny'}})
    _post(client, f'/raporty/{report_id}/delete')
    assert QARDocument.query.filter_by(report_id=report_id).count() == 0


def test_new_photo_does_not_inherit_marks_of_deleted_one(app, client, report):
    _admin(client)
    last = max(report.photos.all(), key=lambda p: p.id)
    shape = {'type': 'rect', 'points': [[0.1, 0.1], [0.5, 0.5]]}
    _save(client, report.id, {'photos': [{'id': last.id, 'shapes': [shape]}]})
    last.filename = 'qar_inny.jpg'   # to samo id, inny plik
    db.session.commit()
    merged = document.build(report, report.document.payload)
    assert all(not p['shapes'] for p in merged['photos'])


def test_permissions(client, report):
    other = User(username='obcy', email='obcy@test.pl', role='kontroler')
    other.set_password('haslo12345')
    db.session.add(other)
    db.session.commit()
    login(client, 'obcy', 'haslo12345')
    expected = 200 if other.can('qar.edit_all') or other.can('qar.edit_closed') else 403
    if not other.can('qar.view_all'):
        expected = 403
    assert client.get(f'/raporty/{report.id}/dokument').status_code == expected
    assert _save(client, report.id, {}).status_code == expected
