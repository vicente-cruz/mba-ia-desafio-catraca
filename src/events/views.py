from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import organizer_required

from . import queries, services
from .constants import CANCELLED, DRAFT
from .forms import EventForm
from .models import Event
from .registry import manage_panels

_FIELD_MAP = {"price_cents": "price"}


def _manage_url(event):
    return f"/organizador/eventos/{event.public_id}/"


def _add_service_errors(form, exc):
    for field, msg in exc.errors.items():
        form.add_error(_FIELD_MAP.get(field, field), msg)


def _render_manage(request, event, status=200, error=None):
    ctx = {
        "event": event,
        "panels": manage_panels(request, event),
        "can_edit": event.status != CANCELLED,
        "can_publish": event.status == DRAFT,
        "error": error,
    }
    return render(request, "events/manage.html", ctx, status=status)


@organizer_required
def event_list(request):
    return render(request, "events/list.html", {"events": queries.events_of(request.user)})


@organizer_required
def event_create(request):
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            event = services.create_event(request.user, form.service_data())
        except services.EventValidationError as exc:
            _add_service_errors(form, exc)
        else:
            return redirect(_manage_url(event))
    return render(request, "events/form.html", {"form": form, "event": None})


@organizer_required
def event_manage(request, public_id):
    event = queries.get_owned_event_or_404(request.user, public_id)
    return _render_manage(request, event)


@organizer_required
def event_edit(request, public_id):
    event = queries.get_owned_event_or_404(request.user, public_id)
    if event.status == CANCELLED:
        return _render_manage(request, event, 409, services.MSG_CANCELLED)
    if request.method != "POST":
        return render(request, "events/form.html", {"form": EventForm.from_event(event), "event": event})
    form = EventForm(request.POST)
    if form.is_valid():
        try:
            services.update_event(public_id, request.user, form.service_data())
        except Event.DoesNotExist:
            raise Http404 from None
        except services.EventNotEditable:
            event.refresh_from_db()
            return _render_manage(request, event, 409, services.MSG_CANCELLED)
        except services.CapacityBelowOccupied as exc:
            form.add_error("capacity", str(exc))
        except services.EventValidationError as exc:
            _add_service_errors(form, exc)
        else:
            return redirect(_manage_url(event))
    return render(request, "events/form.html", {"form": form, "event": event})


@organizer_required
@require_POST
def event_publish(request, public_id):
    event = queries.get_owned_event_or_404(request.user, public_id)
    try:
        services.publish_event(public_id, request.user)
    except Event.DoesNotExist:
        raise Http404 from None
    except services.EventNotEditable:
        event.refresh_from_db()
        return _render_manage(request, event, 409, services.MSG_CANCELLED)
    return redirect(_manage_url(event))
