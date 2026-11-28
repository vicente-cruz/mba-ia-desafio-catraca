import logging
import time

import pytest
from django.db import connection

from events import capacity
from events.constants import CANCELLED, DRAFT
from events.services import CapacityBelowOccupied, update_event
from tickets import services, statuses
from tickets.errors import EventNotAvailable, InvalidPurchase, SoldOut
from tickets.models import CODE_ALPHABET, PaymentJob, Ticket

CARD = "4000000000000003"
EMAIL = "p@example.com"


def buy(event, card=CARD, **kw):
    kw.setdefault("channel", "api")
    return services.purchase_ticket(event.public_id, EMAIL, card, **kw)


@pytest.mark.django_db
def test_purchase_pending_with_job(make_event, settings):
    settings.GATEWAY_MODE = "default"
    event = make_event()
    start = time.monotonic()
    ticket = buy(event)
    assert time.monotonic() - start < 1
    assert ticket.status == "pending"
    job = PaymentJob.objects.get(ticket=ticket)
    assert job.state == "scheduled" and job.outcome == "approved"
    delta = (job.due_at - ticket.created_at).total_seconds()
    assert 29 <= delta <= 41
    assert services.available_seats(event) == 4


@pytest.mark.django_db
def test_ids_codes_price_and_unique_constraint(make_event):
    event = make_event()
    tickets = [buy(event) for _ in range(3)]
    assert len({t.code for t in tickets}) == 3
    for t in tickets:
        assert t.public_id.startswith("tkt_") and len(t.public_id) == 12
        assert len(t.code) == 8 and set(t.code) <= set(CODE_ALPHABET)
        assert t.price_cents == 10000
    with connection.cursor() as cur:
        cur.execute("select indexdef from pg_indexes where tablename='tickets_ticket'")
        assert any("UNIQUE" in row[0] and "(code)" in row[0] for row in cur.fetchall())


@pytest.mark.django_db
def test_code_collision_retries(make_event, monkeypatch):
    event = make_event()
    first = buy(event)
    codes = iter([first.code, first.code, "ZZZZZZZZ"])
    monkeypatch.setattr("tickets.models.generate_code", lambda: next(codes))
    second = buy(event)
    assert second.code == "ZZZZZZZZ"


@pytest.mark.django_db
def test_seats_by_status(make_event, organizer):
    event = make_event(capacity=4)
    for st in ("pending", "confirmed", "declined", "cancelled", "refunded"):
        Ticket.objects.create(event=event, status=st, price_cents=10000, channel="api", buyer_email=EMAIL)
    assert services.occupied_seats(event) == 2
    assert services.available_seats(event) == 2
    event.status = CANCELLED
    assert services.available_seats(event) == 0


@pytest.mark.django_db
def test_provider_registered_for_r03(make_event):
    assert capacity.get_occupancy_provider() is services.occupied_seats


@pytest.mark.django_db
def test_sold_out(make_event):
    event = make_event(capacity=1)
    buy(event)
    with pytest.raises(SoldOut):
        buy(event)
    assert Ticket.objects.filter(event=event).count() == 1
    assert PaymentJob.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize("card", ["123", "400000000000000A", "40000000000000031", "", None, "\uff14" * 16])
def test_invalid_card(make_event, card):
    event = make_event()
    with pytest.raises(InvalidPurchase):
        buy(event, card=card)
    assert Ticket.objects.count() == 0 and PaymentJob.objects.count() == 0


@pytest.mark.django_db
def test_invalid_email(make_event):
    event = make_event()
    with pytest.raises(InvalidPurchase):
        services.purchase_ticket(event.public_id, "nao-e-email", CARD, channel="api")
    assert Ticket.objects.count() == 0


@pytest.mark.django_db
def test_card_never_stored_or_logged(make_event, caplog):
    event = make_event()
    caplog.set_level(logging.DEBUG)
    buy(event)
    assert CARD not in caplog.text
    with connection.cursor() as cur:
        for table in ("tickets_ticket", "tickets_paymentjob"):
            cur.execute(f"select count(*) from {table} t where t::text like %s", [f"%{CARD}%"])
            assert cur.fetchone()[0] == 0


@pytest.mark.django_db
def test_event_unavailable(make_event):
    draft = make_event(status=DRAFT)
    cancelled = make_event(status=CANCELLED)
    for pid in (draft.public_id, cancelled.public_id, "evt_inexiste"):
        with pytest.raises(EventNotAvailable):
            services.purchase_ticket(pid, EMAIL, CARD, channel="api")
    assert Ticket.objects.count() == 0 and PaymentJob.objects.count() == 0
    assert buy(make_event()).status == "pending"


@pytest.mark.django_db
def test_price_snapshot(make_event, organizer):
    event = make_event()
    first = buy(event)
    update_event(event.public_id, organizer, {
        "name": event.name, "starts_at": event.starts_at, "location": event.location,
        "capacity": 5, "price_cents": 15000,
    })
    second = buy(event)
    first.refresh_from_db()
    assert (first.price_cents, second.price_cents) == (10000, 15000)


@pytest.mark.django_db
def test_buyer_and_channel(make_event, participant):
    event = make_event()
    web = buy(event, buyer_user=participant, channel="web")
    api = buy(event, buyer_user=None, channel="api")
    assert (web.buyer_id, web.channel) == (participant.pk, "web")
    assert (api.buyer_id, api.channel) == (None, "api")
    assert list(services.tickets_of_user(participant)) == [web]


@pytest.mark.django_db
def test_lookups_and_stats(make_event):
    event = make_event(capacity=10)
    t = buy(event)
    assert services.get_ticket(t.public_id) == t
    assert services.get_ticket_by_code(t.code.lower()) == t
    assert services.get_ticket("tkt_nope") is None

    def mk(**kw):
        return Ticket.objects.create(event=event, price_cents=10000, channel="api", buyer_email=EMAIL, **kw)

    mk(status="confirmed", checked_in=True)
    mk(status="confirmed")
    mk(status="refunded")
    assert services.event_stats(event) == {
        "confirmed": 2, "pending": 1, "checked_in": 1, "refunded": 1, "revenue_cents": 20000, "available": 7,
    }


@pytest.mark.django_db
def test_r03_with_real_tickets(make_event, organizer):
    event = make_event(capacity=5)
    for st in ("pending", "pending", "confirmed", "declined", "cancelled"):
        Ticket.objects.create(event=event, status=st, price_cents=1, channel="api", buyer_email=EMAIL)

    def edit(cap):
        return update_event(event.public_id, organizer, {
            "name": "Show", "starts_at": event.starts_at, "location": "Bar",
            "capacity": cap, "price_cents": 10000,
        })

    with pytest.raises(CapacityBelowOccupied, match=r"\(3\)"):
        edit(2)
    for cap in (3, 4, 10):
        assert edit(cap).capacity == cap


def test_labels():
    assert statuses.LABELS == {
        "pending": "pendente", "confirmed": "confirmado", "declined": "recusado",
        "cancelled": "cancelado", "refunded": "estornado",
    }
