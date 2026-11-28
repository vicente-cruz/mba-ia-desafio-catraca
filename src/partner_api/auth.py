import hmac
from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt


def json_error(code: str, status: int) -> JsonResponse:
    return JsonResponse({"error": code}, status=status)


def partner_endpoint(*methods):
    """Chave de parceiro (401 antes de tudo) e depois método permitido (405). Sem CSRF."""

    def decorator(view):
        @csrf_exempt
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            supplied = request.headers.get("X-Api-Key", "")
            expected = settings.PARTNER_API_KEY or ""
            if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
                return json_error("unauthorized", 401)
            if request.method not in methods:
                return json_error("method_not_allowed", 405)
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
