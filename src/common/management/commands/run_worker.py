import logging
import signal
import time

from django.core.management.base import BaseCommand

from common import registry

log = logging.getLogger("worker")


class Command(BaseCommand):
    help = "Loop do worker: executa os jobs registrados a cada ciclo (polling)."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=float, default=0.5)
        parser.add_argument("--once", action="store_true")

    def handle(self, *args, **options):
        stop = {"flag": False}
        for sig in (signal.SIGTERM, signal.SIGINT):
            signal.signal(sig, lambda *_: stop.update(flag=True))
        log.info("worker iniciado jobs=%s", [n for n, _ in registry.worker_jobs])
        while not stop["flag"]:
            for name, fn in registry.worker_jobs:
                try:
                    fn()
                except Exception:  # noqa: BLE001 - um job com erro não derruba o worker
                    log.exception("job %s falhou", name)
            if options["once"]:
                return
            time.sleep(options["interval"])
