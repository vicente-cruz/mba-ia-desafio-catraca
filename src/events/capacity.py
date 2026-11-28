"""Ponto de extensão de ocupação (R03). F03 registra o provedor real em AppConfig.ready()."""
from collections.abc import Callable

_provider: Callable | None = None


def register_occupancy_provider(fn: Callable | None) -> None:
    """Registra `fn(event) -> int`; a última registrada vence (None remove)."""
    global _provider
    _provider = fn


def get_occupancy_provider() -> Callable | None:
    return _provider


def occupied_seats(event) -> int:
    return int(_provider(event)) if _provider else 0
