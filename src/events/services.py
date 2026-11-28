from django.db import transaction
from django.utils import timezone

from .capacity import occupied_seats
from .constants import CANCELLED, DRAFT, PUBLISHED
from .models import Event

MSG_PAST = "A data de início deve estar no futuro"
MSG_CAPACITY = "A lotação deve ser um inteiro maior ou igual a 1"
MSG_PRICE = "O preço deve ser maior que zero"
MSG_CANCELLED = "Evento cancelado não pode ser alterado"


class EventNotEditable(Exception):
    def __init__(self):
        super().__init__(MSG_CANCELLED)


class CapacityBelowOccupied(Exception):
    def __init__(self, occupied: int):
        self.occupied = occupied
        super().__init__(f"A lotação não pode ser menor que as vagas ocupadas ({occupied})")


class EventValidationError(Exception):
    def __init__(self, errors: dict[str, str]):
        self.errors = errors
        super().__init__("; ".join(errors.values()))


def lock_event(public_id: str) -> Event:
    """SELECT ... FOR UPDATE do evento (protocolo R07). Exige transaction.atomic ativo."""
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("lock_event exige transaction.atomic() ativo")
    return Event.objects.select_for_update().get(public_id=public_id)


def _clean(data: dict) -> dict:
    errors = {}
    for field in ("name", "location"):
        if not str(data.get(field) or "").strip():
            errors[field] = "Este campo é obrigatório"
    starts_at = data.get("starts_at")
    if starts_at is None or starts_at <= timezone.now():
        errors["starts_at"] = MSG_PAST
    capacity = data.get("capacity")
    if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
        errors["capacity"] = MSG_CAPACITY
    price = data.get("price_cents")
    if not isinstance(price, int) or isinstance(price, bool) or price <= 0:
        errors["price_cents"] = MSG_PRICE
    if errors:
        raise EventValidationError(errors)
    return {
        "name": data["name"].strip(),
        "starts_at": starts_at,
        "location": data["location"].strip(),
        "capacity": capacity,
        "price_cents": price,
    }


def create_event(organizer, data: dict) -> Event:
    clean = _clean(data)
    with transaction.atomic():
        return Event.objects.create(organizer=organizer, status=DRAFT, **clean)


def _locked_owned(public_id, organizer) -> Event:
    event = lock_event(public_id)
    if event.organizer_id != organizer.pk:
        raise Event.DoesNotExist
    return event


def update_event(public_id: str, organizer, data: dict) -> Event:
    with transaction.atomic():
        event = _locked_owned(public_id, organizer)
        if event.status == CANCELLED:
            raise EventNotEditable
        clean = _clean(data)
        occupied = occupied_seats(event)
        if clean["capacity"] < occupied:
            raise CapacityBelowOccupied(occupied)
        for field, value in clean.items():
            setattr(event, field, value)
        event.save()
        return event


def publish_event(public_id: str, organizer) -> Event:
    with transaction.atomic():
        event = _locked_owned(public_id, organizer)
        if event.status == CANCELLED:
            raise EventNotEditable
        if event.status == DRAFT:
            event.status = PUBLISHED
            event.save(update_fields=["status", "updated_at"])
        return event
