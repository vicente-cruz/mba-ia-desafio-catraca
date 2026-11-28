from django.http import Http404

from .constants import PUBLISHED
from .models import Event


def public_events():
    return Event.objects.filter(status=PUBLISHED).order_by("starts_at", "id")


def events_of(organizer):
    return Event.objects.filter(organizer=organizer).order_by("-starts_at", "id")


def get_owned_event_or_404(user, public_id):
    try:
        return Event.objects.get(public_id=public_id, organizer=user)
    except Event.DoesNotExist:
        raise Http404 from None
