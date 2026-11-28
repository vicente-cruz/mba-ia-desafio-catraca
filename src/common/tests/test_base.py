import pytest
from django.core.management import call_command
from django.urls import reverse


@pytest.mark.django_db
def test_healthz_ok(client):
    assert client.get(reverse("healthz")).json() == {"status": "ok"}


@pytest.mark.django_db
def test_seed_is_idempotent():
    call_command("seed")
    call_command("seed")


@pytest.mark.django_db
def test_fallback_home_renders(client):
    assert client.get("/").status_code == 200
