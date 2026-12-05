from decimal import Decimal, ROUND_HALF_UP


def a_centavos(monto: Decimal) -> int:
    """'123.45' -> 12345 (int, para procesado)"""
    return int((monto * 100).to_integral_value(rounding=ROUND_HALF_UP))


def a_pesos(centavos: int) -> str:
    """12345 -> '123.45' (texto, para que el front solo lo muestre)."""
    signo = "-" if centavos < 0 else ""
    pesos, cents = divmod(abs(centavos), 100)
    return f"{signo}{pesos}.{cents:02d}"


def repartir(total_centavos: int, n: int) -> list[int]:
    """Reparte en partes iguales sin perder centavos: 10000 / 3 -> [3334, 3333, 3333]."""
    if n <= 0:
        raise ValueError("n debe ser mayor que cero")
    base, resto = divmod(total_centavos, n)
    return [base + (1 if i < resto else 0) for i in range(n)]


def propina_total(subtotal_centavos: int, porcentaje: int) -> int:
    """Porcentaje entero sobre el subtotal, redondeado hacia arriba en la mitad."""
    return (subtotal_centavos * porcentaje + 50) // 100


def porcentaje_efectivo(propina_centavos: int, monto_centavos: int) -> int:
    """Propina global como % entero del consumo (redondeo a la mitad hacia arriba)."""
    if monto_centavos <= 0:
        return 0
    return (propina_centavos * 200 + monto_centavos) // (2 * monto_centavos)
