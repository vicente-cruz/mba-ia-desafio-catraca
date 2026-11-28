import logging
import re
from datetime import timedelta

from django.conf import settings
from django.db import connection, transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone

from events.constants import CANCELLED, PUBLISHED
from events.models import Event
from events.services import lock_event

from . import gateway, statuses
from .errors import EventNotAvailable, InvalidPurchase, SoldOut
from .models import PaymentJob, Ticket

log = logging.getLogger("tickets")

_CARD_RE = re.compile(r"\d{16}", re.ASCII)
_EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
BATCH_SIZE = 50


def occupied_seats(event) -> int:
    return Ticket.objects.filter(event=event, status__in=statuses.OCCUPYING).count()


def available_seats(event) -> int:
    if event.status == CANCELLED:
        return 0
    return max(event.capacity - occupied_seats(event), 0)


def purchase_ticket(event_public_id, buyer_email, card_number, *, channel, buyer_user=None) -> Ticket:
    """Serviço único de compra (vitrine e API). O lock do evento é liberado no commit; o gateway
    é apenas um `due_at` persistido, então nenhum lock espera resposta externa."""
    card = card_number if isinstance(card_number, str) else ""
    if not _CARD_RE.fullmatch(card):
        raise InvalidPurchase("Número do cartão inválido")
    email = (buyer_email or "").strip() if isinstance(buyer_email, str) else ""
    if not _EMAIL_RE.fullmatch(email):
        raise InvalidPurchase("E-mail inválido")
    outcome, delay = gateway.plan(card, settings.GATEWAY_MODE)
    del card, card_number  # o número não vive além daqui

    with transaction.atomic():
        try:
            event = lock_event(event_public_id)
        except Event.DoesNotExist:
            raise EventNotAvailable("Evento indisponível") from None
        if event.status != PUBLISHED:
            raise EventNotAvailable("Evento indisponível")
        if occupied_seats(event) >= event.capacity:
            raise SoldOut("Ingressos esgotados")
        ticket = Ticket.objects.create(
            event=event,
            status=statuses.PENDING,
            price_cents=event.price_cents,
            channel=channel,
            buyer=buyer_user,
            buyer_email=email,
        )
        PaymentJob.objects.create(
            ticket=ticket,
            outcome=outcome,
            due_at=timezone.now() + timedelta(seconds=delay),
            state=statuses.JOB_SCHEDULED,
        )
    log.info("compra criada ticket_id=%s event_id=%s", ticket.public_id, event.public_id)
    return ticket


def get_ticket(public_id) -> Ticket | None:
    return Ticket.objects.select_related("event").filter(public_id=public_id).first()


def get_ticket_by_code(code) -> Ticket | None:
    return Ticket.objects.select_related("event").filter(code=(code or "").strip().upper()).first()


def tickets_of_user(user):
    return Ticket.objects.select_related("event").filter(buyer=user).order_by("-created_at", "-id")


def event_stats(event) -> dict:
    agg = Ticket.objects.filter(event=event).aggregate(
        confirmed=Count("id", filter=Q(status=statuses.CONFIRMED)),
        pending=Count("id", filter=Q(status=statuses.PENDING)),
        checked_in=Count("id", filter=Q(status=statuses.CONFIRMED, checked_in=True)),
        refunded=Count("id", filter=Q(status=statuses.REFUNDED)),
        revenue_cents=Sum("price_cents", filter=Q(status=statuses.CONFIRMED)),
    )
    agg["revenue_cents"] = agg["revenue_cents"] or 0
    agg["available"] = available_seats(event)
    return agg


def cancel_event_tickets(event) -> None:
    """Estorna confirmados e cancela pendentes. Exige transação ativa e lock do evento já mantido."""
    assert connection.in_atomic_block, "cancel_event_tickets exige transaction.atomic() e lock do evento"
    now = timezone.now()
    tickets = Ticket.objects.filter(event=event)
    affected = list(tickets.filter(status__in=statuses.OCCUPYING).values_list("pk", flat=True))
    tickets.filter(status=statuses.CONFIRMED).update(status=statuses.REFUNDED, updated_at=now)
    tickets.filter(status=statuses.PENDING).update(status=statuses.CANCELLED, updated_at=now)
    PaymentJob.objects.filter(ticket_id__in=affected, state=statuses.JOB_SCHEDULED).update(
        state=statuses.JOB_DISCARDED, processed_at=now
    )


def _process_job(job_id: int, now) -> bool:
    event_id = Ticket.objects.filter(payment_job__pk=job_id).values_list("event_id", flat=True).first()
    if event_id is None:
        return False
    with transaction.atomic():
        public_id = Event.objects.filter(pk=event_id).values_list("public_id", flat=True).get()
        event = lock_event(public_id)  # evento antes do ingresso (protocolo R07)
        job = PaymentJob.objects.select_for_update().get(pk=job_id)
        if job.state != statuses.JOB_SCHEDULED:
            return False
        ticket = Ticket.objects.select_for_update().get(pk=job.ticket_id)
        if event.status != PUBLISHED or ticket.status != statuses.PENDING:
            job.state = statuses.JOB_DISCARDED
        else:
            ticket.status = statuses.CONFIRMED if job.outcome == statuses.APPROVED else statuses.DECLINED
            ticket.save(update_fields=["status", "updated_at"])
            job.state = statuses.JOB_APPLIED
        job.processed_at = now
        job.save(update_fields=["state", "processed_at"])
    return True


def process_due_payments(now=None) -> int:
    """Aplica resultados de jobs vencidos, uma transação curta por job. Idempotente."""
    now = now or timezone.now()
    ids = list(
        PaymentJob.objects.filter(state=statuses.JOB_SCHEDULED, due_at__lte=now)
        .order_by("due_at")
        .values_list("pk", flat=True)[:BATCH_SIZE]
    )
    return sum(1 for job_id in ids if _process_job(job_id, now))
