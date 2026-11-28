import time

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Aguarda o banco aceitar conexões."

    def handle(self, *args, **options):
        for _ in range(60):
            try:
                connection.ensure_connection()
                return
            except Exception:  # noqa: BLE001 - qualquer falha de conexão significa "ainda não"
                time.sleep(1)
        raise CommandError("banco indisponível após 60s")
