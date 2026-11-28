from django.http import Http404
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from accounts.permissions import organizer_required
from events import queries
from events.models import Event
from events.views import _render_manage

from . import services


@organizer_required
@require_POST
def event_checkin(request, public_id):
    event = queries.get_owned_event_or_404(request.user, public_id)
    try:
        result = services.checkin(public_id, request.user, request.POST.get("code", ""))
    except Event.DoesNotExist:
        raise Http404 from None
    request.operations_result = result
    event.refresh_from_db()
    return _render_manage(request, event)


@organizer_required
@require_POST
def event_cancel(request, public_id):
    event = queries.get_owned_event_or_404(request.user, public_id)
    try:
        services.cancel_event(public_id, request.user)
    except Event.DoesNotExist:
        raise Http404 from None
    except services.CancelNotAllowed:
        event.refresh_from_db()
        return _render_manage(request, event, 409, services.MSG_CANCEL_NOT_ALLOWED)
    return redirect(f"/organizador/eventos/{public_id}/")
