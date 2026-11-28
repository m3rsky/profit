"""Eksport kosztorysu do Excela (wcześniej błąd 500: zapis do scalonej komórki)."""
import io

import openpyxl
import pytest

from app import app as flask_app, db
from kosztorys.routes import _run_calc
from models import CabinetType, Quote, QuoteConfig, User
from test_app import login


@pytest.fixture
def quote_id(app):
    with flask_app.app_context():
        cabinet = CabinetType.query.filter_by(code='TEST-XLSX').first()
        if cabinet is None:
            cabinet = CabinetType(code='TEST-XLSX', name='Szafa testowa')
            db.session.add(cabinet)
            db.session.flush()
        quote = Quote(number='KSZ-TEST-XLSX', client_name='Klient Testowy', cabinet_type_id=cabinet.id,
                      created_by_id=User.query.filter_by(username='admin').first().id)
        db.session.add(quote)
        db.session.flush()
        config = QuoteConfig(quote_id=quote.id, width=600, height=800, depth=300)
        db.session.add(config)
        db.session.flush()
        config.calculation = _run_calc(config)
        db.session.commit()
        qid = quote.id
    yield qid
    with flask_app.app_context():
        QuoteConfig.query.filter_by(quote_id=qid).delete()
        Quote.query.filter_by(id=qid).delete()
        CabinetType.query.filter_by(code='TEST-XLSX').delete()
        db.session.commit()


def test_excel_pobiera_sie_i_ma_naglowki_wymiarow(client, quote_id):
    login(client, 'admin', 'Admin1234!')
    resp = client.get(f'/kosztorys/{quote_id}/excel')
    assert resp.status_code == 200
    ws = openpyxl.load_workbook(io.BytesIO(resp.data)).active
    assert ws['A1'].value.startswith('KOSZTORYS  KSZ-TEST-XLSX')
    assert [ws.cell(row=3, column=c).value for c in (1, 2, 3, 4)] == ['TEST-XLSX', 'szer.', 'wys.', 'głęb.']
    assert [ws.cell(row=4, column=c).value for c in (2, 3, 4)] == [600, 800, 300]
