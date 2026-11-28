"""Gateway de pagamento simulado. O atraso é sorteado na compra e persistido em PaymentJob.due_at."""
import random

from . import statuses

_RANGES = {
    "default": {"fast": (2.0, 4.0), "slow": (30.0, 40.0)},
    "fast": {"fast": (0.2, 0.4), "slow": (1.0, 1.5)},  # somente testes automatizados
}


def plan(card_number: str, mode: str = "default") -> tuple[str, float]:
    """Retorna `(outcome, delay_seconds)` pelo último dígito do cartão. Não guarda o número."""
    ranges = _RANGES.get(mode, _RANGES["default"])
    ending = card_number[-4:]
    if ending == "0001":
        outcome, speed = statuses.APPROVED, "fast"
    elif ending == "0003":
        outcome, speed = statuses.APPROVED, "slow"
    elif ending == "0004":
        outcome, speed = statuses.DECLINED_OUTCOME, "slow"
    else:  # 0002 e qualquer outro
        outcome, speed = statuses.DECLINED_OUTCOME, "fast"
    return outcome, random.uniform(*ranges[speed])
