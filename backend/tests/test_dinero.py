import pytest
from decimal import Decimal

from app import dinero


def test_a_centavos_redondea_y_no_pierde():
    assert dinero.a_centavos(Decimal("123.45")) == 12345
    assert dinero.a_centavos(Decimal("0.10")) == 10


def test_a_pesos_formato():
    assert dinero.a_pesos(12345) == "123.45"
    assert dinero.a_pesos(5) == "0.05"
    assert dinero.a_pesos(-195) == "-1.95"


def test_repartir_no_pierde_centavos():
    assert dinero.repartir(10000, 3) == [3334, 3333, 3333]
    assert sum(dinero.repartir(10001, 7)) == 10001
    with pytest.raises(ValueError):
        dinero.repartir(100, 0)


def test_propina_total_redondea_mitad_hacia_arriba():
    assert dinero.propina_total(10000, 10) == 1000
    assert dinero.propina_total(1050, 10) == 105
    assert dinero.propina_total(1005, 10) == 101  # 100.5 -> 101


def test_porcentaje_efectivo():
    assert dinero.porcentaje_efectivo(1000, 10000) == 10
    assert dinero.porcentaje_efectivo(0, 10000) == 0
    assert dinero.porcentaje_efectivo(0, 0) == 0
    assert dinero.porcentaje_efectivo(1500, 10000) == 15
