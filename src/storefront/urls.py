from django.urls import path

from . import views

urlpatterns = [
    path("", views.showcase, name="storefront-home"),
    path("eventos/<str:public_id>/", views.event_detail, name="storefront-event"),
    path("eventos/<str:public_id>/comprar/", views.buy, name="storefront-buy"),
    path("meus-ingressos/", views.my_tickets, name="storefront-my-tickets"),
]
