from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from events.constants import PUBLISHED
from events.models import Event


@pytest.fixture(autouse=True)
def _gateway_fast(settings):
    settings.GATEWAY_MODE = "fast"


@pytest.fixture
def organizer(db):
    return User.objects.create_user("org@example.com", "Senha1234", name="Org", role=User.Role.ORGANIZER)


@pytest.fixture
def participant(db):
    return User.objects.create_user("part@example.com", "Senha1234", name="Part")


@pytest.fixture
def make_event(organizer):
    def make(**over):
        data = {
            "organizer": organizer,
            "name": "Show",
            "starts_at": timezone.now() + timedelta(days=30),
            "location": "Bar",
            "capacity": 5,
            "price_cents": 10000,
            "status": PUBLISHED,
        } | over
        return Event.objects.create(**data)

    return make
