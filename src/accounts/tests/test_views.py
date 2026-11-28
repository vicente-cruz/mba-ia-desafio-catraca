import pytest
from django.test import Client

from accounts.models import User

PWD = "Senha1234"


def signup(client, **over):
    data = {"name": "Ana", "email": "ana@example.com", "password": PWD} | over
    return client.post("/cadastro/", data)


@pytest.mark.django_db
def test_signup_valid_creates_participant_and_logs_in(client):
    resp = signup(client)
    assert resp.status_code == 302
    user = User.objects.get(email="ana@example.com")
    assert user.role == "participant" and user.name == "Ana"
    page = client.get("/")
    assert page.status_code == 200
    assert "ana@example.com" in page.content.decode() and "Sair" in page.content.decode()


@pytest.mark.django_db
def test_signup_get_has_no_role_field(client):
    html = client.get("/cadastro/?role=organizer").content.decode()
    assert 'name="role"' not in html and "organizer" not in html


@pytest.mark.django_db
def test_signup_duplicate_case_insensitive(client):
    signup(client)
    c2 = Client()
    resp = signup(c2, email="ANA@Example.com")
    assert resp.status_code == 200
    assert "Este e-mail já está cadastrado" in resp.content.decode()
    assert User.objects.count() == 1


@pytest.mark.django_db
@pytest.mark.parametrize(
    "over,msg",
    [
        ({"email": "invalido"}, "Informe um e-mail válido"),
        ({"email": ""}, "Informe um e-mail válido"),
        ({"name": ""}, "Informe o seu nome"),
        ({"name": "   "}, "Informe o seu nome"),
        ({"password": "abc123"}, "A senha deve ter ao menos 8 caracteres"),
        ({"password": ""}, "A senha deve ter ao menos 8 caracteres"),
    ],
)
def test_signup_invalid(client, over, msg):
    resp = signup(client, **over)
    assert resp.status_code == 200
    assert msg in resp.content.decode()
    assert User.objects.count() == 0


@pytest.mark.django_db
def test_signup_ignores_role(client):
    assert signup(client, role="organizer", is_staff="on").status_code == 302
    user = User.objects.get()
    assert user.role == "participant" and not user.is_staff


def test_no_public_route_creates_organizer():
    from accounts import urls

    assert [p.name for p in urls.urlpatterns] == ["signup", "login", "logout"]


@pytest.mark.django_db
def test_login_valid_case_insensitive(client, participant):
    for email in ("part@example.com", "PART@Example.com"):
        c = Client()
        resp = c.post("/entrar/", {"email": email, "password": PWD})
        assert resp.status_code == 302 and resp.url == "/"
        assert "Sair" in c.get("/").content.decode()


@pytest.mark.django_db
def test_login_invalid_same_message(client, participant):
    for email, pwd in (("part@example.com", "errada123"), ("nao@existe.com", PWD)):
        resp = client.post("/entrar/", {"email": email, "password": pwd})
        assert resp.status_code == 200
        assert "E-mail ou senha inválidos" in resp.content.decode()


@pytest.mark.django_db
def test_logout_post_ends_session(client, participant):
    client.post("/entrar/", {"email": "part@example.com", "password": PWD})
    assert client.post("/sair/").status_code == 302
    assert "Entrar" in client.get("/").content.decode()
    assert client.get("/sair/").status_code == 405


@pytest.mark.django_db
def test_login_redirect_by_role(organizer, participant):
    assert Client().post("/entrar/", {"email": "org@example.com", "password": PWD}).url == "/organizador/"
    assert Client().post("/entrar/", {"email": "part@example.com", "password": PWD}).url == "/"


@pytest.mark.django_db
def test_login_next_local_and_external(participant):
    data = {"email": "part@example.com", "password": PWD}
    assert Client().post("/entrar/?next=/meus-ingressos/", data).url == "/meus-ingressos/"
    assert Client().post("/entrar/?next=http://evil.example/", data).url == "/"
    assert Client().post("/entrar/", data | {"next": "//evil.example/"}).url == "/"


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/cadastro/", "/entrar/", "/sair/"])
def test_csrf_required(path):
    c = Client(enforce_csrf_checks=True)
    assert c.post(path, {"name": "A", "email": "a@b.co", "password": PWD}).status_code == 403
