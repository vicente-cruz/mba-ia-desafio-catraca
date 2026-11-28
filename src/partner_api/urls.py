from django.urls import path

from . import views

urlpatterns = [
    path("api/partner/events", views.events, name="partner-events"),
    path("api/partner/events/<str:event_id>/purchases", views.purchases, name="partner-purchases"),
    path("api/partner/tickets/<str:ticket_id>", views.ticket_detail, name="partner-ticket"),
]
