PENDING = "pending"
CONFIRMED = "confirmed"
DECLINED = "declined"
CANCELLED = "cancelled"
REFUNDED = "refunded"

STATUS_CHOICES = [
    (PENDING, "pendente"),
    (CONFIRMED, "confirmado"),
    (DECLINED, "recusado"),
    (CANCELLED, "cancelado"),
    (REFUNDED, "estornado"),
]
LABELS = {
    PENDING: "pendente",
    CONFIRMED: "confirmado",
    DECLINED: "recusado",
    CANCELLED: "cancelado",
    REFUNDED: "estornado",
}
OCCUPYING = (PENDING, CONFIRMED)

CHANNEL_WEB = "web"
CHANNEL_API = "api"
CHANNEL_CHOICES = [(CHANNEL_WEB, "web"), (CHANNEL_API, "api")]

APPROVED = "approved"
DECLINED_OUTCOME = "declined"
OUTCOME_CHOICES = [(APPROVED, "approved"), (DECLINED_OUTCOME, "declined")]

JOB_SCHEDULED = "scheduled"
JOB_APPLIED = "applied"
JOB_DISCARDED = "discarded"
JOB_STATE_CHOICES = [(JOB_SCHEDULED, "scheduled"), (JOB_APPLIED, "applied"), (JOB_DISCARDED, "discarded")]
