from django.core.management.base import BaseCommand

from common import registry


class Command(BaseCommand):
    help = "Executa os seeders registrados pelas features. Idempotente."

    def handle(self, *args, **options):
        for name, fn in registry.seeders:
            fn()
            self.stdout.write(f"seed: {name} ok")
