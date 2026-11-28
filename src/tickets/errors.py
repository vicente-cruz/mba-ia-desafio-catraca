class InvalidPurchase(Exception):
    """Cartão ou e-mail inválido."""


class EventNotAvailable(Exception):
    """Evento inexistente, rascunho ou cancelado."""


class SoldOut(Exception):
    """Sem vagas disponíveis."""
