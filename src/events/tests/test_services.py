import threading
from datetime import timedelta

import pytest
from django.db import DatabaseError, close_old_connections, connection, transaction
from django.utils import timezone

from events import capacity, queries, registry, services
from events.constants import CANCELLED, DRAFT, PUBLISHED
from events.models import Event


def data(**over):
    return {
        "name": "E1",
        "starts_at": timezone.now() + timedelta(days=30),
        "location": "Bar",
        "capacity": 2,
        "price_cents": 10000,
    } | over


def test_create_event_draft(organizer):
    e = services.create_event(organizer, data())
    assert e.status == DRAFT and e.public_id.startswith("evt_") and e.price_cents == 10000
    assert e.organizer == organizer


@pytest.mark.parametrize(
    "over,field",
    [
        ({"starts_at": timezone.now() - timedelta(days=1)}, "starts_at"),
        ({"capacity": 0}, "capacity"),
        ({"price_cents": 0}, "price_cents"),
        ({"name": " "}, "name"),
        ({"location": ""}, "location"),
    ],
)
def test_create_invalid(organizer, over, field):
    with pytest.raises(services.EventValidationError) as exc:
        services.create_event(organizer, data(**over))
    assert field in exc.value.errors
    assert Event.objects.count() == 0


def test_update_valid_and_past(organizer):
    e = services.create_event(organizer, data())
    with pytest.raises(services.EventValidationError):
        services.update_event(e.public_id, organizer, data(starts_at=timezone.now() - timedelta(hours=1)))
    u = services.update_event(e.public_id, organizer, data(price_cents=15000, capacity=3))
    assert (u.price_cents, u.capacity) == (15000, 3)


def test_update_other_owner_404(organizer, other_organizer, make_event):
    e = make_event()
    with pytest.raises(Event.DoesNotExist):
        services.update_event(e.public_id, other_organizer, data())
    with pytest.raises(Event.DoesNotExist):
        services.publish_event(e.public_id, other_organizer)


def test_publish_idempotent(organizer, make_event):
    e = make_event()
    assert services.publish_event(e.public_id, organizer).status == PUBLISHED
    assert services.publish_event(e.public_id, organizer).status == PUBLISHED


def test_cancelled_immutable(organizer, make_event):
    e = make_event(status=CANCELLED)
    with pytest.raises(services.EventNotEditable):
        services.update_event(e.public_id, organizer, data(name="X"))
    with pytest.raises(services.EventNotEditable):
        services.publish_event(e.public_id, organizer)
    e.refresh_from_db()
    assert e.name == "Show" and e.status == CANCELLED


def test_capacity_vs_occupied(organizer, make_event):
    e = make_event(capacity=5)
    capacity.register_occupancy_provider(lambda ev: 3)
    with pytest.raises(services.CapacityBelowOccupied) as exc:
        services.update_event(e.public_id, organizer, data(capacity=2))
    assert "ocupadas (3)" in str(exc.value)
    assert services.update_event(e.public_id, organizer, data(capacity=3)).capacity == 3
    assert services.update_event(e.public_id, organizer, data(capacity=10)).capacity == 10


def test_occupied_seats_default_zero(make_event):
    capacity.register_occupancy_provider(None)
    assert capacity.occupied_seats(make_event()) == 0


def test_last_provider_wins(make_event):
    capacity.register_occupancy_provider(lambda e: 1)
    capacity.register_occupancy_provider(lambda e: 4)
    assert capacity.occupied_seats(make_event()) == 4


def test_lock_event_requires_atomic(db, make_event):
    e = make_event()
    # pytest-django envolve em atomic; simula ausência via fora-de-bloco
    with transaction.atomic():
        assert services.lock_event(e.public_id).pk == e.pk
    with pytest.raises(Event.DoesNotExist), transaction.atomic():
        services.lock_event("evt_nope0000")


def test_public_events(organizer, make_event):
    make_event(name="rasc")
    pub = make_event(name="pub", status=PUBLISHED)
    make_event(name="canc", status=CANCELLED)
    assert list(queries.public_events()) == [pub]


def test_get_owned_event_or_404(organizer, other_organizer, make_event):
    from django.http import Http404

    e = make_event()
    assert queries.get_owned_event_or_404(organizer, e.public_id) == e
    with pytest.raises(Http404):
        queries.get_owned_event_or_404(other_organizer, e.public_id)
    with pytest.raises(Http404):
        queries.get_owned_event_or_404(organizer, "evt_xxxxxxxx")


def test_panels_order_and_none():
    saved = list(registry.manage_panels_registry)
    try:
        registry.manage_panels_registry.clear()
        registry.register_manage_panel("b", 30, lambda r, e: "<b>B</b>")
        registry.register_manage_panel("a", 10, lambda r, e: "A")
        registry.register_manage_panel("n", 20, lambda r, e: None)
        registry.register_manage_panel("a", 10, lambda r, e: "A2")
        assert [n for n, _ in registry.manage_panels(None, None)] == ["a", "b"]
        assert registry.manage_panels(None, None)[0][1] == "A2"
    finally:
        registry.manage_panels_registry[:] = saved


@pytest.mark.django_db(transaction=True)
def test_lock_blocks_other_transactions(organizer, make_event):
    e = make_event()
    locked, release, results = threading.Event(), threading.Event(), {}

    def holder():
        try:
            with transaction.atomic():
                services.lock_event(e.public_id)
                locked.set()
                release.wait(10)
        finally:
            connection.close()

    def nowait():
        try:
            with transaction.atomic():
                Event.objects.select_for_update(nowait=True).get(public_id=e.public_id)
            results["nowait"] = "ok"
        except DatabaseError:
            results["nowait"] = "blocked"
        finally:
            connection.close()

    def updater():
        try:
            services.update_event(e.public_id, organizer, data(name="Novo"))
            results["update_done"] = timezone.now()
        finally:
            connection.close()

    t1 = threading.Thread(target=holder)
    t1.start()
    assert locked.wait(10)
    t2 = threading.Thread(target=nowait)
    t2.start()
    t2.join(10)
    assert results["nowait"] == "blocked"
    t3 = threading.Thread(target=updater)
    t3.start()
    t3.join(1.5)
    assert t3.is_alive() and "update_done" not in results
    released = timezone.now()
    release.set()
    t1.join(10)
    t3.join(10)
    assert results["update_done"] >= released
    close_old_connections()
    e.refresh_from_db()
    assert e.name == "Novo"
