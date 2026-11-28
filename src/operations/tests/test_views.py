import pytest

from events.constants import CANCELLED, DRAFT, PUBLISHED
from tickets import statuses


@pytest.fixture
def org_client(client, organizer):
    client.force_login(organizer)
    return client


def checkin_url(e):
    return f"/organizador/eventos/{e.public_id}/checkin/"


def cancel_url(e):
    return f"/organizador/eventos/{e.public_id}/cancelar/"


def test_checkin_http_sequence(org_client, make_event, make_ticket):
    e = make_event()
    c1, c2 = make_ticket(e), make_ticket(e, statuses.PENDING)
    other = make_ticket(make_event())
    expected = [
        (c1.code, "Entrada liberada"), (c1.code, "Ingresso já utilizado"),
        (c2.code, "Ingresso não confirmado"), ("ZZZZZZZZ", "Ingresso inválido para este evento"),
        (other.code, "Ingresso inválido para este evento"), (c1.code.lower() + " ", "Ingresso já utilizado"),
    ]
    for code, msg in expected:
        resp = org_client.post(checkin_url(e), {"code": code})
        assert resp.status_code == 200 and msg in resp.content.decode()
    c1.refresh_from_db()
    c2.refresh_from_db()
    assert c1.checked_in and not c2.checked_in


def test_manage_page_has_panels(org_client, make_event):
    e = make_event()
    html = org_client.get(f"/organizador/eventos/{e.public_id}/").content.decode()
    assert 'name="code"' in html and "Cancelar evento" in html
    org_client.post(cancel_url(e))
    html = org_client.get(f"/organizador/eventos/{e.public_id}/").content.decode()
    assert "Cancelar evento" not in html and "Evento cancelado" in html and 'name="code"' in html


def test_cancel_flow_and_conflicts(org_client, make_event, make_ticket):
    e = make_event()
    t = make_ticket(e)
    assert org_client.post(cancel_url(e)).status_code == 302
    e.refresh_from_db()
    t.refresh_from_db()
    assert e.status == CANCELLED and t.status == statuses.REFUNDED
    base = f"/organizador/eventos/{e.public_id}"
    for url in (f"{base}/editar/", f"{base}/publicar/"):
        assert org_client.post(url, {}).status_code == 409
    resp = org_client.post(cancel_url(e))
    assert resp.status_code == 409 and "Só eventos publicados podem ser cancelados" in resp.content.decode()
    draft = make_event(status=DRAFT)
    resp = org_client.post(cancel_url(draft))
    assert resp.status_code == 409 and "Só eventos publicados podem ser cancelados" in resp.content.decode()
    draft.refresh_from_db()
    assert draft.status == DRAFT


def test_r13_and_roles(client, make_event, make_ticket, other_organizer, participant):
    e = make_event()
    t = make_ticket(e)
    client.force_login(other_organizer)
    assert client.post(checkin_url(e), {"code": t.code}).status_code == 404
    assert client.post(cancel_url(e)).status_code == 404
    client.force_login(participant)
    assert client.post(checkin_url(e), {"code": t.code}).status_code == 403
    assert client.post(cancel_url(e)).status_code == 403
    client.logout()
    assert client.post(checkin_url(e), {"code": t.code}).status_code == 302
    assert client.post(cancel_url(e)).status_code == 302
    e.refresh_from_db()
    t.refresh_from_db()
    assert e.status == PUBLISHED and not t.checked_in and t.status == statuses.CONFIRMED


def test_csrf_and_get(make_event, organizer):
    from django.test import Client

    c = Client(enforce_csrf_checks=True)
    c.force_login(organizer)
    e = make_event()
    assert c.post(cancel_url(e)).status_code == 403
    assert c.get(cancel_url(e)).status_code == 405
