from django.contrib.auth import authenticate, login, logout
from django.db import IntegrityError
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, SignupForm
from .models import User
from .permissions import role_home


def _after_login(request, user):
    """Organizador vai ao painel; participante vai a `next` local ou `/`."""
    if user.role == User.Role.ORGANIZER:
        return redirect(role_home(user))
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(role_home(user))


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            # `role` nunca vem do formulário: cadastro público só cria participante.
            user = User.objects.create_user(data["email"], data["password"], name=data["name"])
        except IntegrityError:
            form.add_error("email", "Este e-mail já está cadastrado")
        else:
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            return _after_login(request, user)
    return render(request, "accounts/signup.html", {"form": form})


def login_view(request):
    form = LoginForm(request.POST or None)
    error = None
    if request.method == "POST":
        user = None
        if form.is_valid():
            user = authenticate(
                request,
                username=form.cleaned_data["email"].strip(),
                password=form.cleaned_data["password"],
            )
        if user is not None:
            login(request, user)
            return _after_login(request, user)
        error = "E-mail ou senha inválidos"
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    return render(request, "accounts/login.html", {"form": form, "error": error, "next": next_url})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("/")
