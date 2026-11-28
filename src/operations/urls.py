from django.urls import path

from . import views

urlpatterns = [
    path("organizador/eventos/<str:public_id>/checkin/", views.event_checkin, name="operations-checkin"),
    path("organizador/eventos/<str:public_id>/cancelar/", views.event_cancel, name="operations-cancel"),
]
