import pytest

from common.formatting import format_brl


@pytest.mark.parametrize(
    "cents,expected",
    [
        (0, "R$ 0,00"),
        (5, "R$ 0,05"),
        (10000, "R$ 100,00"),
        (123456, "R$ 1.234,56"),
        (100000000, "R$ 1.000.000,00"),
        (-250, "-R$ 2,50"),
    ],
)
def test_format_brl(cents, expected):
    assert format_brl(cents) == expected
