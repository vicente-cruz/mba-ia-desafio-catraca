from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from events import capacity
from events.models import Event


@pytest.fixture(autouse=True)
def _reset_provider():
    previous = capacity.get_occupancy_provider()
    yield
    capacity.register_occupancy_provider(previous)


@pytest.fixture
def organizer(db):
    return User.objects.create_user("org@example.com", "Senha1234", name="Org", role=User.Role.ORGANIZER)


@pytest.fixture
def other_organizer(db):
    return User.objects.create_user("org2@example.com", "Senha1234", name="Org2", role=User.Role.ORGANIZER)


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
        } | over
        return Event.objects.create(**data)

    return make
