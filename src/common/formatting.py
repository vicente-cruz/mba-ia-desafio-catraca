def format_brl(cents: int) -> str:
    """Centavos -> "R$ 1.234,56" (separador de milhar ponto, decimal vírgula)."""
    sign = "-" if cents < 0 else ""
    reais, centavos = divmod(abs(int(cents)), 100)
    return f"{sign}R$ {reais:,}".replace(",", ".") + f",{centavos:02d}"
