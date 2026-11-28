from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied

from .models import User


def role_home(user):
    return "/organizador/" if user.role == User.Role.ORGANIZER else "/"


def _role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role != role:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


organizer_required = _role_required(User.Role.ORGANIZER)
participant_required = _role_required(User.Role.PARTICIPANT)
