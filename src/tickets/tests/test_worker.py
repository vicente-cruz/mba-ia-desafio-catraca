from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from common import registry
from events.constants import CANCELLED
from events.services import lock_event
from tickets import services
from tickets.models import PaymentJob, Ticket

EMAIL = "p@example.com"
OK, NO = "4000000000000001", "4000000000000002"


def buy(event, card=OK):
    return services.purchase_ticket(event.public_id, EMAIL, card, channel="api")


def later():
    return timezone.now() + timedelta(minutes=5)


@pytest.mark.django_db
def test_not_due_is_untouched(make_event):
    t = buy(make_event())
    assert services.process_due_payments() == 0
    t.refresh_from_db()
    assert t.status == "pending"


@pytest.mark.django_db
def test_approved_and_declined_release_seat(make_event):
    event = make_event(capacity=2)
    a, d = buy(event, OK), buy(event, NO)
    assert services.available_seats(event) == 0
    assert services.process_due_payments(later()) == 2
    a.refresh_from_db(), d.refresh_from_db()
    assert (a.status, d.status) == ("confirmed", "declined")
    assert services.available_seats(event) == 1
    assert PaymentJob.objects.filter(state="applied", processed_at__isnull=False).count() == 2


@pytest.mark.django_db
def test_idempotent(make_event):
    t = buy(make_event())
    assert services.process_due_payments(later()) == 1
    job = PaymentJob.objects.get(ticket=t)
    first = job.processed_at
    for _ in range(3):
        assert services.process_due_payments(later()) == 0
    job.refresh_from_db()
    assert job.processed_at == first and job.state == "applied"


@pytest.mark.django_db
def test_discard_when_event_cancelled(make_event):
    event = make_event()
    t = buy(event)
    with transaction.atomic():
        ev = lock_event(event.public_id)
        ev.status = CANCELLED
        ev.save()
    services.process_due_payments(later())
    t.refresh_from_db()
    assert t.status == "pending"
    assert PaymentJob.objects.get(ticket=t).state == "discarded"


@pytest.mark.django_db
def test_discard_when_ticket_not_pending(make_event):
    t = buy(make_event())
    Ticket.objects.filter(pk=t.pk).update(status="cancelled")
    services.process_due_payments(later())
    t.refresh_from_db()
    assert t.status == "cancelled"
    assert PaymentJob.objects.get(ticket=t).state == "discarded"


@pytest.mark.django_db
def test_run_worker_once_applies_job(make_event):
    t = buy(make_event())
    PaymentJob.objects.filter(ticket=t).update(due_at=timezone.now() - timedelta(seconds=1))
    assert "payments" in [n for n, _ in registry.worker_jobs]
    call_command("run_worker", "--once")
    t.refresh_from_db()
    assert t.status == "confirmed"


@pytest.mark.django_db
def test_cancel_event_tickets(make_event):
    event = make_event(capacity=10)

    def mk(**kw):
        return Ticket.objects.create(event=event, price_cents=1, channel="api", buyer_email=EMAIL, **kw)

    c1 = mk(status="confirmed")
    c2 = mk(status="confirmed", checked_in=True)
    p = buy(event)
    d = mk(status="declined")
    with transaction.atomic():
        lock_event(event.public_id)
        services.cancel_event_tickets(event)
    for x in (c1, c2, p, d):
        x.refresh_from_db()
    assert (c1.status, c2.status, p.status, d.status) == ("refunded", "refunded", "cancelled", "declined")
    assert c2.checked_in is True
    assert PaymentJob.objects.get(ticket=p).state == "discarded"


@pytest.mark.django_db
def test_cancel_event_tickets_requires_transaction(make_event, django_db_blocker):
    event = make_event()
    with django_db_blocker.unblock(), pytest.raises(AssertionError):
        # pytest-django envolve em atomic; simula chamada fora de transação
        from unittest import mock

        with mock.patch("tickets.services.connection") as conn:
            conn.in_atomic_block = False
            services.cancel_event_tickets(event)
