import secrets
import string

from django.conf import settings
from django.db import IntegrityError, models, transaction

from . import statuses

_ID_ALPHABET = string.ascii_lowercase + string.digits
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_public_id() -> str:
    return "tkt_" + "".join(secrets.choice(_ID_ALPHABET) for _ in range(8))


def generate_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))


class Ticket(models.Model):
    public_id = models.CharField(max_length=12, unique=True, editable=False)
    event = models.ForeignKey("events.Event", on_delete=models.PROTECT, related_name="tickets")
    code = models.CharField(max_length=8, unique=True, editable=False)
    status = models.CharField(max_length=10, choices=statuses.STATUS_CHOICES, default=statuses.PENDING)
    price_cents = models.PositiveIntegerField()
    channel = models.CharField(max_length=3, choices=statuses.CHANNEL_CHOICES)
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets"
    )
    buyer_email = models.EmailField()
    checked_in = models.BooleanField(default=False)
    checked_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["event", "status"], name="tickets_tk_event_status_idx")]

    def __str__(self):
        return f"{self.public_id} ({self.status})"

    @property
    def status_label(self) -> str:
        return statuses.LABELS[self.status]

    def save(self, *args, **kwargs):
        """Gera public_id e code únicos (retry em colisão, dentro de savepoint)."""
        if self.pk or (self.public_id and self.code):
            return super().save(*args, **kwargs)
        for _ in range(10):
            self.public_id = self.public_id or generate_public_id()
            self.code = generate_code()
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                clash_id = Ticket.objects.filter(public_id=self.public_id).exists()
                clash_code = Ticket.objects.filter(code=self.code).exists()
                if not (clash_id or clash_code):
                    raise
                if clash_id:
                    self.public_id = ""
        raise RuntimeError("não foi possível gerar identificadores únicos do ingresso")


class PaymentJob(models.Model):
    """Resultado simulado do gateway agendado na compra. Nunca guarda o número do cartão."""

    ticket = models.OneToOneField(Ticket, on_delete=models.CASCADE, related_name="payment_job")
    outcome = models.CharField(max_length=8, choices=statuses.OUTCOME_CHOICES)
    due_at = models.DateTimeField(db_index=True)
    state = models.CharField(max_length=9, choices=statuses.JOB_STATE_CHOICES, default=statuses.JOB_SCHEDULED)
    processed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
