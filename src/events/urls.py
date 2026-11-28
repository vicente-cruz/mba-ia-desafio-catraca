from django.urls import path

from . import views

urlpatterns = [
    path("organizador/", views.event_list, name="events-list"),
    path("organizador/eventos/novo/", views.event_create, name="events-create"),
    path("organizador/eventos/<str:public_id>/", views.event_manage, name="events-manage"),
    path("organizador/eventos/<str:public_id>/editar/", views.event_edit, name="events-edit"),
    path("organizador/eventos/<str:public_id>/publicar/", views.event_publish, name="events-publish"),
]
