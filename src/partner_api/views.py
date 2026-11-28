import json
import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from django.utils import timezone

from events.queries import public_events
from tickets import services
from tickets.errors import EventNotAvailable, InvalidPurchase, SoldOut

from .auth import json_error, partner_endpoint

_CARD_RE = re.compile(r"\d{16}", re.ASCII)


def _event_json(event) -> dict:
    return {
        "id": event.public_id,
        "name": event.name,
        "startsAt": timezone.localtime(event.starts_at).isoformat(timespec="seconds"),
        "priceCents": int(event.price_cents),
        "availableSeats": services.available_seats(event),
    }


def _parse_purchase(request):
    """Devolve (email, card) ou None se o corpo for inválido."""
    try:
        body = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(body, dict):
        return None
    email, card = body.get("buyerEmail"), body.get("cardNumber")
    if not isinstance(email, str) or not isinstance(card, str) or not _CARD_RE.fullmatch(card):
        return None
    email = email.strip()
    try:
        validate_email(email)
    except ValidationError:
        return None
    return email, card


@partner_endpoint("GET")
def events(request):
    return JsonResponse([_event_json(e) for e in public_events()], safe=False)


@partner_endpoint("POST")
def purchases(request, event_id):
    parsed = _parse_purchase(request)
    if parsed is None:
        return json_error("invalid_request", 422)
    email, card = parsed
    try:
        ticket = services.purchase_ticket(event_id, email, card, channel="api")
    except InvalidPurchase:
        return json_error("invalid_request", 422)
    except EventNotAvailable:
        return json_error("event_not_available", 404)
    except SoldOut:
        return json_error("sold_out", 409)
    payload = {"ticketId": ticket.public_id, "code": ticket.code, "status": ticket.status}
    return JsonResponse(payload, status=202)


@partner_endpoint("GET")
def ticket_detail(request, ticket_id):
    ticket = services.get_ticket(ticket_id)
    if ticket is None:
        return json_error("ticket_not_found", 404)
    return JsonResponse(
        {
            "ticketId": ticket.public_id,
            "code": ticket.code,
            "eventId": ticket.event.public_id,
            "status": ticket.status,
            "checkedIn": ticket.checked_in,
        }
    )
