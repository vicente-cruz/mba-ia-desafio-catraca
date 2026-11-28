from dataclasses import dataclass

from django.db import transaction
from django.utils import timezone

from events.constants import CANCELLED, PUBLISHED
from events.models import Event
from events.services import lock_event
from tickets import statuses
from tickets.models import Ticket
from tickets.services import cancel_event_tickets

MSG_INVALID = "Ingresso inválido para este evento"
MSG_EVENT_CANCELLED = "Evento cancelado"
MSG_NOT_CONFIRMED = "Ingresso não confirmado"
MSG_USED = "Ingresso já utilizado"
MSG_OK = "Entrada liberada"
MSG_CANCEL_NOT_ALLOWED = "Só eventos publicados podem ser cancelados"


class CancelNotAllowed(Exception):
    def __init__(self):
        super().__init__(MSG_CANCEL_NOT_ALLOWED)


@dataclass(frozen=True)
class CheckinResult:
    message: str
    ok: bool


def _locked_owned(public_id, owner) -> Event:
    event = lock_event(public_id)  # evento primeiro (protocolo R07)
    if event.organizer_id != owner.pk:
        raise Event.DoesNotExist
    return event


def checkin(event_public_id, owner, raw_code) -> CheckinResult:
    code = (raw_code or "").strip().upper()
    with transaction.atomic():
        event = _locked_owned(event_public_id, owner)
        ticket = Ticket.objects.select_for_update().filter(code=code).first() if code else None
        if ticket is None or ticket.event_id != event.id:
            return CheckinResult(MSG_INVALID, False)
        if event.status == CANCELLED:
            return CheckinResult(MSG_EVENT_CANCELLED, False)
        if ticket.status != statuses.CONFIRMED:
            return CheckinResult(MSG_NOT_CONFIRMED, False)
        if ticket.checked_in:
            return CheckinResult(MSG_USED, False)
        ticket.checked_in = True
        ticket.checked_in_at = timezone.now()
        ticket.save(update_fields=["checked_in", "checked_in_at", "updated_at"])
        return CheckinResult(MSG_OK, True)


def cancel_event(event_public_id, owner) -> Event:
    with transaction.atomic():
        event = _locked_owned(event_public_id, owner)
        if event.status != PUBLISHED:
            raise CancelNotAllowed
        event.status = CANCELLED
        event.save(update_fields=["status", "updated_at"])
        cancel_event_tickets(event)
        return event
