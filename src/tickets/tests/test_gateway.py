import pytest

from tickets import gateway

CASES = [
    ("4000000000000001", "approved", (2.0, 4.0)),
    ("4000000000000002", "declined", (2.0, 4.0)),
    ("4000000000000003", "approved", (30.0, 40.0)),
    ("4000000000000004", "declined", (30.0, 40.0)),
    ("4000000000009999", "declined", (2.0, 4.0)),
]


@pytest.mark.parametrize("card,outcome,bounds", CASES)
def test_default_mode_distribution(card, outcome, bounds):
    delays = []
    for _ in range(600):
        got, delay = gateway.plan(card, "default")
        assert got == outcome
        delays.append(delay)
    assert bounds[0] <= min(delays) and max(delays) <= bounds[1]
    assert max(delays) - min(delays) > (bounds[1] - bounds[0]) / 2  # realmente sorteado


def test_fast_mode_is_shorter():
    assert all(0.2 <= gateway.plan("4000000000000001", "fast")[1] <= 0.4 for _ in range(100))
    assert all(1.0 <= gateway.plan("4000000000000003", "fast")[1] <= 1.5 for _ in range(100))
