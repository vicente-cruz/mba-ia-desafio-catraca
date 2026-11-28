import secrets
import string

from django.conf import settings
from django.db import IntegrityError, models, transaction

from .constants import DRAFT, STATUS_CHOICES

_ALPHABET = string.ascii_lowercase + string.digits


def generate_public_id() -> str:
    return "evt_" + "".join(secrets.choice(_ALPHABET) for _ in range(8))


class Event(models.Model):
    public_id = models.CharField(max_length=12, unique=True, editable=False)
    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="events")
    name = models.CharField("nome", max_length=160)
    starts_at = models.DateTimeField("início")
    location = models.CharField("local", max_length=200)
    capacity = models.PositiveIntegerField("lotação")
    price_cents = models.PositiveIntegerField("preço (centavos)")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="events_event_capacity_gte_1"),
            models.CheckConstraint(condition=models.Q(price_cents__gt=0), name="events_event_price_gt_0"),
            models.CheckConstraint(
                condition=models.Q(status__in=["draft", "published", "cancelled"]),
                name="events_event_status_valid",
            ),
        ]

    def __str__(self):
        return f"{self.public_id} {self.name}"

    def save(self, *args, **kwargs):
        if self.public_id:
            return super().save(*args, **kwargs)
        for _ in range(10):
            self.public_id = generate_public_id()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if Event.objects.filter(public_id=self.public_id).exists():
                    continue
                raise
        raise RuntimeError("não foi possível gerar public_id único")
