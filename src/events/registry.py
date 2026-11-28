"""Painéis da página de gestão do evento. Outras features registram em AppConfig.ready().

`render(request, event) -> str | None` (HTML seguro, ex.: render_to_string); None omite o painel.
"""
from collections.abc import Callable

from django.utils.safestring import mark_safe

manage_panels_registry: list[tuple[str, int, Callable]] = []


def register_manage_panel(name: str, order: int, render: Callable) -> None:
    manage_panels_registry[:] = [p for p in manage_panels_registry if p[0] != name] + [(name, order, render)]


def manage_panels(request, event) -> list[tuple[str, str]]:
    """Lista `(name, html)` ordenada por `order`, ignorando painéis que devolvem None."""
    result = []
    for name, _order, render in sorted(manage_panels_registry, key=lambda p: p[1]):
        html = render(request, event)
        if html is not None:
            result.append((name, mark_safe(html)))
    return result
