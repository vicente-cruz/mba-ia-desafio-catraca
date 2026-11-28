import re
from datetime import timedelta

import pytest
from django.utils import timezone

from events import registry
from events.constants import CANCELLED, DRAFT, PUBLISHED
from events.models import Event


def fmt(days):
    return (timezone.localtime() + timedelta(days=days)).strftime("%Y-%m-%dT20:00")


def payload(**over):
    return {"name": "E1", "starts_at": fmt(30), "location": "Bar", "capacity": "2", "price": "100,00"} | over


@pytest.fixture
def org_client(client, organizer):
    client.force_login(organizer)
    return client


def test_create_ok(org_client, organizer):
    resp = org_client.post("/organizador/eventos/novo/", payload())
    e = Event.objects.get()
    assert resp.status_code == 302 and resp["Location"] == f"/organizador/eventos/{e.public_id}/"
    assert e.status == DRAFT and e.price_cents == 10000 and e.organizer == organizer
    assert "E1" in org_client.get("/organizador/").content.decode()


@pytest.mark.parametrize("price,cents", [("100.00", 10000), ("1.234,56", 123456), ("0,5", 50), ("10", 1000)])
def test_price_formats(org_client, price, cents):
    org_client.post("/organizador/eventos/novo/", payload(price=price))
    assert Event.objects.get().price_cents == cents


@pytest.mark.parametrize(
    "over,msg",
    [
        ({"starts_at": fmt(-1)}, "A data de início deve estar no futuro"),
        ({"capacity": "0"}, "A lotação deve ser um inteiro maior ou igual a 1"),
        ({"capacity": "abc"}, "A lotação deve ser um inteiro maior ou igual a 1"),
        ({"capacity": "1.5"}, "A lotação deve ser um inteiro maior ou igual a 1"),
        ({"price": "0"}, "O preço deve ser maior que zero"),
        ({"price": "-5"}, "O preço deve ser maior que zero"),
        ({"price": "1,234"}, "no máximo 2 casas"),
        ({"price": "abc"}, "preço válido"),
        ({"name": ""}, "Este campo é obrigatório"),
        ({"location": ""}, "Este campo é obrigatório"),
    ],
)
def test_create_invalid(org_client, over, msg):
    resp = org_client.post("/organizador/eventos/novo/", payload(**over))
    assert resp.status_code == 200 and msg in resp.content.decode()
    assert Event.objects.count() == 0


def test_edit_flow(org_client, make_event):
    e = make_event()
    url = f"/organizador/eventos/{e.public_id}/editar/"
    assert "Show" in org_client.get(url).content.decode()
    resp = org_client.post(url, payload(starts_at=fmt(-1)))
    assert resp.status_code == 200 and "deve estar no futuro" in resp.content.decode()
    e.refresh_from_db()
    assert e.name == "Show" and e.price_cents == 10000
    resp = org_client.post(url, payload(price="150,00", capacity="3"))
    assert resp.status_code == 302
    e.refresh_from_db()
    assert (e.price_cents, e.capacity) == (15000, 3)


def test_edit_capacity_below_occupied(org_client, make_event):
    from events import capacity

    capacity.register_occupancy_provider(lambda ev: 3)
    e = make_event(capacity=5)
    resp = org_client.post(f"/organizador/eventos/{e.public_id}/editar/", payload(capacity="2"))
    assert resp.status_code == 200 and "ocupadas (3)" in resp.content.decode()
    e.refresh_from_db()
    assert e.capacity == 5


def test_publish_twice(org_client, make_event):
    e = make_event()
    url = f"/organizador/eventos/{e.public_id}/publicar/"
    assert org_client.get(url).status_code == 405
    for _ in range(2):
        assert org_client.post(url).status_code == 302
        e.refresh_from_db()
        assert e.status == PUBLISHED


def test_cancelled_409(org_client, make_event):
    e = make_event(status=CANCELLED)
    base = f"/organizador/eventos/{e.public_id}/"
    for resp in (
        org_client.post(base + "editar/", payload(name="Outro")),
        org_client.get(base + "editar/"),
        org_client.post(base + "publicar/"),
    ):
        assert resp.status_code == 409
        assert "Evento cancelado" in resp.content.decode()
    e.refresh_from_db()
    assert e.name == "Show" and e.status == CANCELLED
    html = org_client.get(base).content.decode()
    assert "Evento cancelado" in html
    assert "Editar" not in html and "Publicar" not in html and "/editar/" not in html


def test_manage_page(org_client, make_event):
    e = make_event()
    r1 = org_client.get(f"/organizador/eventos/{e.public_id}/")
    html = r1.content.decode()
    assert r1.status_code == 200
    for s in ("Show", "Bar", "R$ 100,00", "rascunho", "Editar", "Publicar", e.public_id):
        assert s in html
    again = org_client.get(f"/organizador/eventos/{e.public_id}/").content.decode()
    assert re.sub(r'value="[A-Za-z0-9]{64}"', "", again) == re.sub(r'value="[A-Za-z0-9]{64}"', "", html)
    org_client.post(f"/organizador/eventos/{e.public_id}/publicar/")
    html = org_client.get(f"/organizador/eventos/{e.public_id}/").content.decode()
    assert "publicado" in html and "Publicar" not in html and "Editar" in html


def test_manage_panels_rendered_in_order(org_client, make_event):
    saved = list(registry.manage_panels_registry)
    try:
        registry.register_manage_panel("zz", 30, lambda r, e: f"<i>PZ-{e.name}</i>")
        registry.register_manage_panel("aa", 10, lambda r, e: "<i>PA</i>")
        registry.register_manage_panel("none", 20, lambda r, e: None)
        e = make_event()
        html = org_client.get(f"/organizador/eventos/{e.public_id}/").content.decode()
        assert html.index("PA") < html.index("PZ-Show")
    finally:
        registry.manage_panels_registry[:] = saved


def test_isolation_between_organizers(client, make_event, other_organizer):
    e = make_event(name="SegredoDeA")
    client.force_login(other_organizer)
    assert "SegredoDeA" not in client.get("/organizador/").content.decode()
    base = f"/organizador/eventos/{e.public_id}/"
    for resp in (client.get(base), client.get(base + "editar/"), client.post(base + "publicar/"),
                 client.post(base + "editar/", payload())):
        assert resp.status_code == 404
        assert "SegredoDeA" not in resp.content.decode()
    e.refresh_from_db()
    assert e.status == DRAFT


def test_roles(client, participant, make_event):
    e = make_event()
    client.force_login(participant)
    assert client.get("/organizador/").status_code == 403
    assert client.get("/organizador/eventos/novo/").status_code == 403
    assert client.get(f"/organizador/eventos/{e.public_id}/").status_code == 403


def test_anonymous_redirects(client, make_event):
    e = make_event()
    url = f"/organizador/eventos/{e.public_id}/"
    resp = client.get(url)
    assert resp.status_code == 302 and resp["Location"] == f"/entrar/?next={url}"
    assert client.get("/organizador/").status_code == 302
    assert client.post(url + "publicar/").status_code == 302
