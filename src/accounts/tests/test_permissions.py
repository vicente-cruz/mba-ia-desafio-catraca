import pytest
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import RequestFactory

from accounts.models import User
from accounts.permissions import organizer_required, participant_required, role_home


def _view(request):
    return HttpResponse("ok")


def _call(decorator, user):
    request = RequestFactory().get("/x/?a=1")
    request.user = user
    return decorator(_view)(request)


class Anon:
    is_authenticated = False


@pytest.mark.parametrize("decorator", [organizer_required, participant_required])
def test_permissions_visitor_redirects_to_login(decorator):
    resp = _call(decorator, Anon())
    assert resp.status_code == 302
    assert resp.url.startswith("/entrar/?next=")
    assert "%2Fx%2F%3Fa%3D1" in resp.url or "/x/%3Fa%3D1" in resp.url


def test_permissions_organizer_required(organizer, participant):
    assert _call(organizer_required, organizer).status_code == 200
    with pytest.raises(PermissionDenied):
        _call(organizer_required, participant)


def test_permissions_participant_required(organizer, participant):
    assert _call(participant_required, participant).status_code == 200
    with pytest.raises(PermissionDenied):
        _call(participant_required, organizer)


def test_permissions_role_home(organizer, participant):
    assert role_home(organizer) == "/organizador/"
    assert role_home(participant) == "/"
    assert User.Role.ORGANIZER == "organizer"
