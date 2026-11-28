from datetime import timedelta

import pytest
from django.utils import timezone

from accounts.models import User
from events.constants import CANCELLED, DRAFT, PUBLISHED
from events.models import Event

KEY = "catraca-demo-partner-key"


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.GATEWAY_MODE = "fast"
    settings.PARTNER_API_KEY = KEY


@pytest.fixture
def headers():
    return {"HTTP_X_API_KEY": KEY, "content_type": "application/json"}


@pytest.fixture
def organizer(db):
    return User.objects.create_user("org@example.com", "Senha1234", name="Org", role=User.Role.ORGANIZER)


@pytest.fixture
def make_event(organizer):
    def make(**over):
        data = {
            "organizer": organizer,
            "name": "Show",
            "starts_at": timezone.now() + timedelta(days=30),
            "location": "Bar",
            "capacity": 2,
            "price_cents": 10000,
            "status": PUBLISHED,
        } | over
        return Event.objects.create(**data)

    return make


@pytest.fixture
def draft(make_event):
    return make_event(status=DRAFT)


@pytest.fixture
def cancelled(make_event):
    return make_event(status=CANCELLED)
