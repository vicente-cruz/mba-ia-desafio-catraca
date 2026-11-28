import json
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connections
from django.test.utils import override_settings

from tickets import services

KEY = "catraca-demo-partner-key"


def _post(url, i):
    req = urllib.request.Request(
        url,
        data=json.dumps({"buyerEmail": f"carga{i}@example.com", "cardNumber": "4000000000000001"}).encode(),
        headers={"X-Api-Key": KEY, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        return exc.code


@pytest.fixture(scope="session")
def static_url():
    # o handler do live_server (sessão) exige STATIC_URL, que o projeto não define
    with override_settings(STATIC_URL="/static/"):
        yield


@pytest.mark.django_db(transaction=True)
def test_http_burst_exactly_capacity(static_url, live_server, make_event, settings):
    settings.PARTNER_API_KEY = KEY
    settings.GATEWAY_MODE = "fast"
    for _round in range(10):
        event = make_event(capacity=5)
        url = f"{live_server.url}/api/partner/events/{event.public_id}/purchases"
        with ThreadPoolExecutor(30) as pool:
            codes = list(pool.map(_post, [url] * 30, range(30)))
        assert Counter(codes) == {202: 5, 409: 25}, Counter(codes)
        assert services.occupied_seats(event) == 5
        assert services.available_seats(event) == 0
    connections.close_all()
