from django.db import connection
from django.http import JsonResponse
from django.shortcuts import render


def healthz(request):
    """Readiness real: consulta o banco."""
    with connection.cursor() as cur:
        cur.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


def fallback_home(request):
    return render(request, "common/home.html")
