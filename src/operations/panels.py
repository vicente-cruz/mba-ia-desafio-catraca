from django.middleware.csrf import get_token
from django.template.loader import render_to_string

from events.constants import CANCELLED, PUBLISHED


def render_checkin_panel(request, event):
    result = getattr(request, "operations_result", None)
    return render_to_string(
        "operations/checkin_panel.html",
        {"event": event, "result": result, "csrf_token": get_token(request)},
    )


def render_cancel_panel(request, event):
    if event.status not in (PUBLISHED, CANCELLED):
        return None
    return render_to_string(
        "operations/cancel_panel.html",
        {"event": event, "cancelled": event.status == CANCELLED, "csrf_token": get_token(request)},
    )
