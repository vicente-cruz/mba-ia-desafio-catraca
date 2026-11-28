import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from django.db import connection

from events.services import CapacityBelowOccupied, update_event
from tickets import services
from tickets.errors import SoldOut

CARD = "4000000000000003"


def _run_threads(n, fn):
    barrier = threading.Barrier(n)
    results = []

    def worker(i):
        try:
            barrier.wait(timeout=30)
            return ("ok", fn(i))
        except Exception as exc:  # noqa: BLE001
            return ("err", exc)
        finally:
            connection.close()

    with ThreadPoolExecutor(n) as pool:
        results = list(pool.map(worker, range(n)))
    return results


def _buyer(public_id):
    return lambda i: services.purchase_ticket(public_id, f"u{i}@example.com", CARD, channel="api")


@pytest.mark.django_db(transaction=True)
def test_concurrency_exactly_capacity_succeeds(make_event):
    for _round in range(10):
        event = make_event(capacity=5)
        results = _run_threads(30, _buyer(event.public_id))
        oks = [r for r in results if r[0] == "ok"]
        sold_out = [r for r in results if r[0] == "err" and isinstance(r[1], SoldOut)]
        assert len(oks) == 5 and len(sold_out) == 25, results
        assert services.occupied_seats(event) == 5


@pytest.mark.django_db(transaction=True)
def test_concurrency_different_events_do_not_interfere(make_event):
    events = [make_event(capacity=2) for _ in range(3)]
    results = _run_threads(
        18, lambda i: services.purchase_ticket(events[i % 3].public_id, "a@example.com", CARD, channel="api")
    )
    assert sum(r[0] == "ok" for r in results) == 6
    assert all(services.occupied_seats(e) == 2 for e in events)


@pytest.mark.django_db(transaction=True)
def test_edit_vs_purchase_concurrency(make_event, organizer):
    for _round in range(5):
        event = make_event(capacity=20)

        def op(i, event=event):
            if i % 4 == 0:
                cap = 20 - (i // 4) * 3
                return update_event(event.public_id, organizer, {
                    "name": "Show", "starts_at": event.starts_at, "location": "Bar",
                    "capacity": cap, "price_cents": 10000,
                })
            return services.purchase_ticket(event.public_id, "a@example.com", CARD, channel="api")

        results = _run_threads(24, op)
        event.refresh_from_db()
        occupied = services.occupied_seats(event)
        assert occupied <= event.capacity
        for kind, val in results:
            if kind == "err":
                assert isinstance(val, (SoldOut, CapacityBelowOccupied)), val
