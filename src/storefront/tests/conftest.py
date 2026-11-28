from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from accounts.models import User
from events.constants import PUBLISHED
from events.models import Event

PASSWORD = "Senha1234"


@pytest.fixture(autouse=True)
def _gateway_fast(settings):
    settings.GATEWAY_MODE = "fast"


@pytest.fixture
def organizer(db):
    return User.objects.create_user("org@example.com", PASSWORD, name="Org", role=User.Role.ORGANIZER)


@pytest.fixture
def p1(db):
    return User.objects.create_user("p1@example.com", PASSWORD, name="P1")


@pytest.fixture
def p2(db):
    return User.objects.create_user("p2@example.com", PASSWORD, name="P2")


@pytest.fixture
def make_event(organizer):
    def make(**over):
        data = {
            "organizer": organizer,
            "name": "Show",
            "starts_at": timezone.now() + timedelta(days=30),
            "location": "Bar",
            "capacity": 3,
            "price_cents": 5000,
            "status": PUBLISHED,
        } | over
        return Event.objects.create(**data)

    return make


@pytest.fixture
def login():
    def do(user):
        c = Client()
        c.force_login(user)
        return c

    return do
