from .models import User

SEED_PASSWORD = "Catraca@123"
SEED_USERS = [
    ("organizador.a@catraca.test", "Organizador A", User.Role.ORGANIZER),
    ("organizador.b@catraca.test", "Organizador B", User.Role.ORGANIZER),
    ("participante@catraca.test", "Participante", User.Role.PARTICIPANT),
]


def seed_users():
    """Idempotente: cria só o que falta; nunca redefine senha de usuário existente."""
    for email, name, role in SEED_USERS:
        if not User.objects.filter(email__iexact=email).exists():
            User.objects.create_user(email, SEED_PASSWORD, name=name, role=role)
