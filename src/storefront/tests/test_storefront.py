from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from events.constants import CANCELLED, DRAFT
from tickets import statuses
from tickets.models import Ticket
from tickets.services import process_due_payments

OK, DECLINE = "4000000000000001", "4000000000000002"


def buy(client, event, card):
    return client.post(f"/eventos/{event.public_id}/comprar/", {"card_number": card})


def test_showcase_public_lists_only_published(client, make_event):
    p = make_event(name="Publicado")
    make_event(name="Rascunho", status=DRAFT)
    make_event(name="Cancelado", status=CANCELLED)
    r = client.get("/")
    body = r.content.decode()
    assert r.status_code == 200
    assert "Publicado" in body and "Bar" in body and "R$ 50,00" in body and "3 vagas" in body
    assert "Rascunho" not in body and "Cancelado" not in body
    p.name = "Editado"
    p.save()
    assert "Editado" in client.get("/").content.decode()


def test_draft_published_appears(client, make_event):
    e = make_event(name="Depois", status=DRAFT)
    assert "Depois" not in client.get("/").content.decode()
    e.status = "published"
    e.save()
    assert "Depois" in client.get("/").content.decode()


def test_sold_out_and_409(make_event, p1, p2, login):
    e = make_event(capacity=1)
    c2 = login(p2)
    page_before = c2.get(f"/eventos/{e.public_id}/")
    assert "Comprar" in page_before.content.decode()
    assert buy(login(p1), e, "4000000000000003").status_code == 302
    for url in ("/", f"/eventos/{e.public_id}/"):
        body = c2.get(url).content.decode()
        assert "Ingressos esgotados" in body and "card_number" not in body
    r = buy(c2, e, OK)
    assert r.status_code == 409 and "Ingressos esgotados" in r.content.decode()
    assert Ticket.objects.count() == 1


def test_purchase_flow_pending_then_confirmed(make_event, p1, login):
    e = make_event()
    c = login(p1)
    r = buy(c, e, OK)
    assert r.status_code == 302 and r["Location"] == "/meus-ingressos/"
    t = Ticket.objects.get()
    assert t.channel == "web" and t.buyer == p1 and t.status == statuses.PENDING
    body = c.get("/meus-ingressos/").content.decode()
    assert "pendente" in body and t.code in body and "Show" in body
    process_due_payments(timezone.now() + timedelta(minutes=5))
    assert "confirmado" in c.get("/meus-ingressos/").content.decode()


def test_declined_frees_seat(make_event, p1, login):
    e = make_event(capacity=1)
    c = login(p1)
    buy(c, e, DECLINE)
    assert "Ingressos esgotados" in c.get(f"/eventos/{e.public_id}/").content.decode()
    process_due_payments(timezone.now() + timedelta(minutes=5))
    assert "recusado" in c.get("/meus-ingressos/").content.decode()
    assert "1 vaga" in c.get("/").content.decode()


def test_my_tickets_isolated(make_event, p1, p2, login):
    e = make_event()
    buy(login(p1), e, OK)
    buy(login(p2), e, OK)
    t1 = Ticket.objects.get(buyer=p1)
    t2 = Ticket.objects.get(buyer=p2)
    b1 = login(p1).get("/meus-ingressos/").content.decode()
    assert t1.code in b1 and t2.code not in b1


def test_errors(make_event, p1, login):
    c = login(p1)
    e = make_event()
    r = buy(c, e, "123")
    assert r.status_code == 400 and "Número do cartão inválido" in r.content.decode()
    assert Ticket.objects.count() == 0
    d = make_event(status=DRAFT)
    for ev in (d,):
        r = buy(c, ev, OK)
        assert r.status_code == 404 and "Evento indisponível" in r.content.decode()
    r = c.post("/eventos/evt_zzzz9999/comprar/", {"card_number": OK})
    assert r.status_code == 404 and "Evento indisponível" in r.content.decode()
    assert c.get("/eventos/evt_zzzz9999/").status_code == 404
    assert c.get(f"/eventos/{d.public_id}/").status_code == 404
    assert Ticket.objects.count() == 0


def test_roles_and_csrf(make_event, organizer, p1, client):
    e = make_event()
    r = buy(client, e, OK)
    assert r.status_code == 302 and r["Location"].startswith("/entrar/?next=")
    oc = Client()
    oc.force_login(organizer)
    assert buy(oc, e, OK).status_code == 403
    assert oc.get("/meus-ingressos/").status_code == 403
    assert client.get("/meus-ingressos/").status_code == 302
    pc = Client(enforce_csrf_checks=True)
    pc.force_login(p1)
    assert buy(pc, e, OK).status_code == 403
    assert Ticket.objects.count() == 0


def test_visitor_sees_login_link(client, make_event):
    e = make_event()
    body = client.get(f"/eventos/{e.public_id}/").content.decode()
    assert "/entrar/" in body and "card_number" not in body


@pytest.mark.parametrize("path", ["/eventos/evt_aaaaaaaa/comprar/"])
def test_buy_get_not_allowed(path, p1, login):
    assert login(p1).get(path).status_code == 405
