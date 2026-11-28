import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from events.constants import CANCELLED, DRAFT
from events.models import Event
from operations.services import CancelNotAllowed, cancel_event, checkin
from tickets import services as tsvc
from tickets import statuses
from tickets.errors import EventNotAvailable
from tickets.models import PaymentJob

CARD = "4000000000000003"


def test_checkin_messages_precedence(make_event, make_ticket, organizer):
    event, other = make_event(), make_event()
    t = make_ticket(event)
    pend = make_ticket(event, statuses.PENDING)
    foreign = make_ticket(other)
    assert checkin(event.public_id, organizer, t.code).message == "Entrada liberada"
    assert checkin(event.public_id, organizer, t.code).message == "Ingresso já utilizado"
    assert checkin(event.public_id, organizer, pend.code).message == "Ingresso não confirmado"
    assert checkin(event.public_id, organizer, "ZZZZZZZZ").message == "Ingresso inválido para este evento"
    assert checkin(event.public_id, organizer, "").message == "Ingresso inválido para este evento"
    assert checkin(event.public_id, organizer, foreign.code).message == "Ingresso inválido para este evento"
    t.refresh_from_db()
    assert t.checked_in and t.checked_in_at
    pend.refresh_from_db()
    assert not pend.checked_in


def test_checkin_case_and_space(make_event, make_ticket, organizer):
    event = make_event()
    t = make_ticket(event)
    r = checkin(event.public_id, organizer, f" {t.code.lower()} ")
    assert r.ok and r.message == "Entrada liberada"


@pytest.mark.parametrize("st", [statuses.DECLINED, statuses.CANCELLED, statuses.REFUNDED])
def test_checkin_non_confirmed(make_event, make_ticket, organizer, st):
    event = make_event()
    t = make_ticket(event, st)
    assert checkin(event.public_id, organizer, t.code).message == "Ingresso não confirmado"


def test_checkin_cancelled_event_precedence(make_event, make_ticket, organizer):
    event = make_event()
    t = make_ticket(event)
    other = make_ticket(make_event())
    cancel_event(event.public_id, organizer)
    assert checkin(event.public_id, organizer, t.code).message == "Evento cancelado"
    assert checkin(event.public_id, organizer, other.code).message == "Ingresso inválido para este evento"
    assert checkin(event.public_id, organizer, "ZZZZZZZZ").message == "Ingresso inválido para este evento"


def test_checkin_other_owner_does_not_exist(make_event, make_ticket, other_organizer):
    event = make_event()
    t = make_ticket(event)
    with pytest.raises(Event.DoesNotExist):
        checkin(event.public_id, other_organizer, t.code)
    t.refresh_from_db()
    assert not t.checked_in


def test_cancel_transitions_and_preserves_checkin(make_event, make_ticket, organizer):
    event = make_event()
    t1 = make_ticket(event, checked_in=True, checked_in_at=timezone.now())
    t2 = make_ticket(event)
    t3 = make_ticket(event, statuses.PENDING)
    t4 = make_ticket(event, statuses.DECLINED)
    cancel_event(event.public_id, organizer)
    event.refresh_from_db()
    assert event.status == CANCELLED
    for t in (t1, t2, t3, t4):
        t.refresh_from_db()
    assert (t1.status, t2.status, t3.status, t4.status) == ("refunded", "refunded", "cancelled", "declined")
    assert t1.checked_in and not t2.checked_in


def test_cancel_irreversible_and_not_allowed(make_event, organizer, other_organizer):
    event, draft = make_event(), make_event(status=DRAFT)
    cancel_event(event.public_id, organizer)
    with pytest.raises(CancelNotAllowed, match="Só eventos publicados podem ser cancelados"):
        cancel_event(event.public_id, organizer)
    with pytest.raises(CancelNotAllowed):
        cancel_event(draft.public_id, organizer)
    draft.refresh_from_db()
    assert draft.status == DRAFT
    with pytest.raises(Event.DoesNotExist):
        cancel_event(make_event().public_id, other_organizer)


def test_late_payment_response_discarded(make_event, organizer, settings):
    settings.GATEWAY_MODE = "default"
    event = make_event()
    t_late = tsvc.purchase_ticket(event.public_id, "a@example.com", "4000000000000003", channel="api")
    cancel_event(event.public_id, organizer)
    assert tsvc.process_due_payments(now=timezone.now() + timedelta(seconds=120)) == 0
    t_late.refresh_from_db()
    assert t_late.status == statuses.CANCELLED
    assert PaymentJob.objects.get(ticket=t_late).state == statuses.JOB_DISCARDED


def _run_threads(n, fn):
    barrier = threading.Barrier(n)

    def worker(i):
        try:
            barrier.wait(timeout=30)
            return ("ok", fn(i))
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)
        finally:
            connection.close()

    with ThreadPoolExecutor(n) as pool:
        return list(pool.map(worker, range(n)))


@pytest.mark.django_db(transaction=True)
def test_checkin_concurrent(make_event, make_ticket, organizer):
    event = make_event()
    t = make_ticket(event)
    results = _run_threads(10, lambda i: checkin(event.public_id, organizer, t.code))
    msgs = [r[1].message for r in results if r[0] == "ok"]
    assert len(msgs) == 10
    assert msgs.count("Entrada liberada") == 1 and msgs.count("Ingresso já utilizado") == 9


@pytest.mark.django_db(transaction=True)
def test_cancel_vs_purchase_concurrent(make_event, organizer):
    for _round in range(5):
        event = make_event(capacity=30)

        def op(i, event=event):
            if i == 10:
                return cancel_event(event.public_id, organizer)
            return tsvc.purchase_ticket(event.public_id, f"u{i}@example.com", CARD, channel="api")

        results = _run_threads(20, op)
        for kind, val in results:
            if kind == "err":
                assert isinstance(val, EventNotAvailable), val
        event.refresh_from_db()
        assert event.status == CANCELLED
        assert not event.tickets.filter(status__in=statuses.OCCUPYING).exists()
        assert not PaymentJob.objects.filter(ticket__event=event, state=statuses.JOB_SCHEDULED).exists()
