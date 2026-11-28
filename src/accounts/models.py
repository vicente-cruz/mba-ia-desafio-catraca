from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

from .managers import UserManager


class User(AbstractUser):
    class Role(models.TextChoices):
        ORGANIZER = "organizer", "Organizador"
        PARTICIPANT = "participant", "Participante"

    email = models.EmailField("e-mail", unique=True)
    name = models.CharField("nome", max_length=120)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PARTICIPANT)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]

    objects = UserManager()

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="accounts_user_email_lower_uniq")]

    def __str__(self):
        return self.email
