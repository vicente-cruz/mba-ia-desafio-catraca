import pytest
from django.core.management import call_command

from accounts.models import User

EMAILS = ["organizador.a@catraca.test", "organizador.b@catraca.test", "participante@catraca.test"]


@pytest.mark.django_db
def test_seed_twice_creates_three_users_and_keeps_credentials(client):
    call_command("seed")
    call_command("seed")
    users = User.objects.filter(email__in=EMAILS)
    assert users.count() == 3
    assert sorted(u.role for u in users) == ["organizer", "organizer", "participant"]
    for email in EMAILS:
        assert client.post("/entrar/", {"email": email, "password": "Catraca@123"}).status_code == 302
        client.post("/sair/")


@pytest.mark.django_db
def test_seed_does_not_reset_password():
    call_command("seed")
    u = User.objects.get(email=EMAILS[2])
    u.set_password("Outra@1234")
    u.save()
    call_command("seed")
    assert User.objects.get(email=EMAILS[2]).check_password("Outra@1234")
