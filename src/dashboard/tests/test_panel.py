import re

import pytest

from events.constants import CANCELLED
from tickets import statuses


def metrics(client, event):
    resp = client.get(f"/organizador/eventos/{event.public_id}/")
    assert resp.status_code == 200
    html = resp.content.decode()
    return dict(re.findall(r'<dd data-metric="(\w+)">([^<]*)</dd>', html)), html


@pytest.fixture
def org_client(client, organizer):
    client.force_login(organizer)
    return client


def test_counts_and_revenue(org_client, make_event, make_ticket):
    e = make_event(capacity=5)
    make_ticket(e, statuses.PENDING)
    make_ticket(e)
    make_ticket(e, checked_in=True)
    make_ticket(e, statuses.DECLINED)
    other = make_event()
    make_ticket(other, statuses.REFUNDED)
    m, html = metrics(org_client, e)
    assert m == {"confirmed": "2", "pending": "1", "checked_in": "1", "available": "2",
                 "revenue": "R$ 200,00", "refunded": "0"}
    for label in ["Confirmados", "Pendentes", "Check-ins", "Vagas disponíveis", "Receita", "Estornados"]:
        assert f"<dt>{label}</dt>" in html
    assert "Editar" in html and "Cancelar" in html


def test_revenue_uses_price_at_purchase(org_client, make_event, make_ticket):
    e = make_event(capacity=2, price_cents=10000)
    make_ticket(e)
    make_ticket(e)
    e.capacity, e.price_cents = 3, 15000
    e.save()
    make_ticket(e)
    m, _ = metrics(org_client, e)
    assert m["confirmed"] == "3" and m["available"] == "0" and m["revenue"] == "R$ 350,00"


def test_after_cancellation(org_client, make_event, make_ticket):
    e = make_event()
    make_ticket(e, statuses.REFUNDED)
    make_ticket(e, statuses.CANCELLED)
    e.status = CANCELLED
    e.save()
    m, _ = metrics(org_client, e)
    assert m["confirmed"] == "0" and m["pending"] == "0" and m["available"] == "0"
    assert m["revenue"] == "R$ 0,00" and m["refunded"] == "1"


def test_access(client, make_event, make_ticket, other_organizer, participant):
    e = make_event(name="Segredo")
    make_ticket(e)
    url = f"/organizador/eventos/{e.public_id}/"
    r = client.get(url)
    assert r.status_code == 302 and r["Location"].startswith("/entrar/")
    client.force_login(other_organizer)
    r = client.get(url)
    body = r.content.decode()
    assert r.status_code == 404 and "Segredo" not in body and "Confirmados" not in body
    client.force_login(participant)
    assert client.get(url).status_code == 403
