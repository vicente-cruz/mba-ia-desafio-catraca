import pytest

from accounts.models import User


@pytest.fixture
def organizer(db):
    return User.objects.create_user("org@example.com", "Senha1234", name="Org", role=User.Role.ORGANIZER)


@pytest.fixture
def participant(db):
    return User.objects.create_user("part@example.com", "Senha1234", name="Part")
