from django.urls import path

from . import views

urlpatterns = [
    path("cadastro/", views.signup, name="signup"),
    path("entrar/", views.login_view, name="login"),
    path("sair/", views.logout_view, name="logout"),
]
