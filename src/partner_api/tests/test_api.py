import json

import pytest
from django.urls import reverse
from django.utils import timezone

from tickets import services
from tickets.models import Ticket

OK, NO = "4000000000000001", "4000000000000002"
VALID = {"buyerEmail": "t2@example.com", "cardNumber": "4000000000000004"}


def post(client, headers, event_id, body, raw=False):
    data = body if raw else json.dumps(body)
    return client.post(f"/api/partner/events/{event_id}/purchases", data, **headers)


def assert_err(resp, status, code):
    assert resp.status_code == status
    assert resp.json() == {"error": code}
    assert resp["Content-Type"].startswith("application/json")


@pytest.mark.django_db
def test_key_required_on_all_routes(client, make_event):
    event = make_event()
    for key in (None, "errada"):
        h = {} if key is None else {"HTTP_X_API_KEY": key}
        assert_err(client.get("/api/partner/events", **h), 401, "unauthorized")
        assert_err(
            client.post(f"/api/partner/events/{event.public_id}/purchases", json.dumps(VALID),
                        content_type="application/json", **h),
            401, "unauthorized",
        )
        assert_err(client.get("/api/partner/tickets/tkt_x", **h), 401, "unauthorized")


@pytest.mark.django_db
def test_wrong_method_after_key(client, headers):
    assert_err(client.post("/api/partner/events", "{}", **headers), 405, "method_not_allowed")
    key = headers["HTTP_X_API_KEY"]
    r = client.get("/api/partner/events/evt_x/purchases", HTTP_X_API_KEY=key)
    assert_err(r, 405, "method_not_allowed")
    assert_err(client.post("/api/partner/events", "{}", content_type="application/json"), 401, "unauthorized")


@pytest.mark.django_db
def test_urls_reverse():
    assert reverse("partner-events") == "/api/partner/events"


@pytest.mark.django_db
def test_listing_contract(client, headers, make_event, draft, cancelled):
    p = make_event(name="P")
    resp = client.get("/api/partner/events", HTTP_X_API_KEY=headers["HTTP_X_API_KEY"])
    assert resp.status_code == 200
    data = resp.json()
    assert [e["id"] for e in data] == [p.public_id]
    e = data[0]
    assert set(e) == {"id", "name", "startsAt", "priceCents", "availableSeats"}
    assert e["name"] == "P" and e["priceCents"] == 10000 and type(e["priceCents"]) is int
    assert e["availableSeats"] == 2 and type(e["availableSeats"]) is int
    assert e["startsAt"].endswith("-03:00")
    assert e["startsAt"] == timezone.localtime(p.starts_at).isoformat(timespec="seconds")


@pytest.mark.django_db
def test_listing_ordered_by_start(client, headers, make_event):
    from datetime import timedelta

    late = make_event(starts_at=timezone.now() + timedelta(days=60))
    early = make_event(starts_at=timezone.now() + timedelta(days=10))
    resp = client.get("/api/partner/events", HTTP_X_API_KEY=headers["HTTP_X_API_KEY"])
    ids = [e["id"] for e in resp.json()]
    assert ids == [early.public_id, late.public_id]


@pytest.mark.django_db
def test_purchase_202_occupies_seat_and_has_no_buyer(client, headers, make_event):
    event = make_event()
    resp = post(client, headers, event.public_id, VALID)
    assert resp.status_code == 202
    body = resp.json()
    assert set(body) == {"ticketId", "code", "status"}
    assert body["status"] == "pending" and len(body["code"]) == 8 and body["ticketId"].startswith("tkt_")
    assert services.available_seats(event) == 1
    listed = client.get("/api/partner/events", HTTP_X_API_KEY=headers["HTTP_X_API_KEY"]).json()
    assert listed[0]["availableSeats"] == 1
    t = Ticket.objects.get(public_id=body["ticketId"])
    assert t.buyer is None and t.channel == "api" and t.buyer_email == "t2@example.com"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body,raw",
    [
        ({"buyerEmail": "t@example.com", "cardNumber": "123"}, False),
        ({"buyerEmail": "t@example.com", "cardNumber": 4000000000000001}, False),
        ({"buyerEmail": "t@example.com", "cardNumber": "40000000000000a1"}, False),
        ({"buyerEmail": "x", "cardNumber": OK}, False),
        ({"buyerEmail": 5, "cardNumber": OK}, False),
        ({"cardNumber": OK}, False),
        ({"buyerEmail": "t@example.com"}, False),
        ([1], False),
        ("{malformed", True),
        ("", True),
    ],
)
def test_invalid_body_422_even_for_unknown_event(client, headers, make_event, body, raw):
    event = make_event()
    assert_err(post(client, headers, event.public_id, body, raw), 422, "invalid_request")
    assert_err(post(client, headers, "evt_inexistente", body, raw), 422, "invalid_request")
    assert Ticket.objects.count() == 0


@pytest.mark.django_db
def test_event_not_available_404(client, headers, draft, cancelled):
    body = {"buyerEmail": "t@example.com", "cardNumber": OK}
    for eid in ("evt_inexistente", draft.public_id, cancelled.public_id):
        assert_err(post(client, headers, eid, body), 404, "event_not_available")


@pytest.mark.django_db
def test_sold_out_409(client, headers, make_event):
    event = make_event(capacity=1)
    body = {"buyerEmail": "t@example.com", "cardNumber": OK}
    assert post(client, headers, event.public_id, body).status_code == 202
    assert_err(post(client, headers, event.public_id, body), 409, "sold_out")
    listed = client.get("/api/partner/events", HTTP_X_API_KEY=headers["HTTP_X_API_KEY"]).json()
    assert listed[0]["availableSeats"] == 0


@pytest.mark.django_db
def test_card_never_stored(client, headers, make_event):
    event = make_event()
    post(client, headers, event.public_id, {"buyerEmail": "t@example.com", "cardNumber": OK})
    from django.core import serializers

    dump = serializers.serialize("json", list(Ticket.objects.all()))
    assert OK not in dump


@pytest.mark.django_db
def test_ticket_lookup_any_channel(client, headers, make_event, participant_ticket):
    event = make_event()
    body = post(client, headers, event.public_id, VALID).json()
    h = {"HTTP_X_API_KEY": headers["HTTP_X_API_KEY"]}
    r = client.get(f"/api/partner/tickets/{body['ticketId']}", **h)
    assert r.status_code == 200
    assert r.json() == {
        "ticketId": body["ticketId"], "code": body["code"], "eventId": event.public_id,
        "status": "pending", "checkedIn": False,
    }
    web = participant_ticket(event)
    r = client.get(f"/api/partner/tickets/{web.public_id}", **h)
    assert r.status_code == 200 and r.json()["eventId"] == event.public_id
    assert_err(client.get("/api/partner/tickets/tkt_inexistente", **h), 404, "ticket_not_found")


@pytest.fixture
def participant_ticket(db):
    from accounts.models import User

    user = User.objects.create_user("part@example.com", "Senha1234", name="Part")

    def make(event):
        return services.purchase_ticket(
            event.public_id, "part@example.com", OK, channel="web", buyer_user=user
        )

    return make


@pytest.mark.django_db
def test_transitions_reflected(client, headers, make_event):
    from datetime import timedelta

    event = make_event(capacity=2)
    h = {"HTTP_X_API_KEY": headers["HTTP_X_API_KEY"]}
    ok = post(client, headers, event.public_id, {"buyerEmail": "a@example.com", "cardNumber": OK}).json()
    no = post(client, headers, event.public_id, {"buyerEmail": "b@example.com", "cardNumber": NO}).json()
    assert services.available_seats(event) == 0
    services.process_due_payments(timezone.now() + timedelta(minutes=5))
    assert client.get(f"/api/partner/tickets/{ok['ticketId']}", **h).json()["status"] == "confirmed"
    assert client.get(f"/api/partner/tickets/{no['ticketId']}", **h).json()["status"] == "declined"
    assert client.get("/api/partner/events", **h).json()[0]["availableSeats"] == 1
