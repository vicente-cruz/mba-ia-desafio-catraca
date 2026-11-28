"""Pontos de extensão compartilhados entre features (registrados em AppConfig.ready()).

- seeders: funções idempotentes executadas por `manage.py seed`.
- worker_jobs: funções `() -> int` (itens processados) executadas a cada ciclo de `manage.py run_worker`.
"""
from collections.abc import Callable

seeders: list[tuple[str, Callable[[], None]]] = []
worker_jobs: list[tuple[str, Callable[[], int]]] = []


def register_seeder(name: str, fn: Callable[[], None]) -> None:
    seeders[:] = [s for s in seeders if s[0] != name] + [(name, fn)]


def register_worker_job(name: str, fn: Callable[[], int]) -> None:
    worker_jobs[:] = [j for j in worker_jobs if j[0] != name] + [(name, fn)]
