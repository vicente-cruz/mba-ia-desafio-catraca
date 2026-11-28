from django.template.loader import render_to_string

from common.formatting import format_brl
from tickets.services import event_stats


def render_dashboard_panel(request, event):
    stats = event_stats(event)
    metrics = [
        ("Confirmados", "confirmed", stats["confirmed"]),
        ("Pendentes", "pending", stats["pending"]),
        ("Check-ins", "checked_in", stats["checked_in"]),
        ("Vagas disponíveis", "available", stats["available"]),
        ("Receita", "revenue", format_brl(stats["revenue_cents"])),
        ("Estornados", "refunded", stats["refunded"]),
    ]
    return render_to_string("dashboard/panel.html", {"metrics": metrics})
