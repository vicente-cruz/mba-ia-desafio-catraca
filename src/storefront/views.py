from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import participant_required
from common.formatting import format_brl
from events.constants import PUBLISHED
from events.models import Event
from events.queries import public_events
from tickets import statuses
from tickets.errors import EventNotAvailable, InvalidPurchase, SoldOut
from tickets.services import available_seats, purchase_ticket, tickets_of_user

UNAVAILABLE = "Evento indisponível"


def _card(event):
    seats = available_seats(event)
    return {"event": event, "price": format_brl(event.price_cents), "seats": seats, "sold_out": seats <= 0}


def _unavailable(request):
    return render(request, "storefront/unavailable.html", {"message": UNAVAILABLE}, status=404)


def _published_or_none(public_id):
    return Event.objects.filter(public_id=public_id, status=PUBLISHED).first()


def _render_detail(request, event, status=200, error=None):
    is_participant = request.user.is_authenticated and request.user.role == User.Role.PARTICIPANT
    ctx = _card(event) | {"error": error, "can_buy": is_participant}
    return render(request, "storefront/event_detail.html", ctx, status=status)


def showcase(request):
    cards = [_card(e) for e in public_events()]
    return render(request, "storefront/showcase.html", {"cards": cards})


def event_detail(request, public_id):
    event = _published_or_none(public_id)
    if event is None:
        return _unavailable(request)
    return _render_detail(request, event)


@require_POST
@participant_required
def buy(request, public_id):
    event = _published_or_none(public_id)
    if event is None:
        return _unavailable(request)
    try:
        purchase_ticket(
            public_id,
            request.user.email,
            request.POST.get("card_number", ""),
            channel=statuses.CHANNEL_WEB,
            buyer_user=request.user,
        )
    except InvalidPurchase as exc:
        return _render_detail(request, event, status=400, error=str(exc))
    except SoldOut as exc:
        return _render_detail(request, event, status=409, error=str(exc))
    except EventNotAvailable:
        return _unavailable(request)
    return redirect("/meus-ingressos/")


@participant_required
def my_tickets(request):
    rows = [
        {"ticket": t, "label": statuses.LABELS.get(t.status, t.status)} for t in tickets_of_user(request.user)
    ]
    return render(request, "storefront/my_tickets.html", {"rows": rows})
