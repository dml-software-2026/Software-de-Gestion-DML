"""#439: N° factura y pagos desde las planillas del cliente (sin base)."""
import pytest

from CODIGO_FUENTE.scripts.cargar_historico import _clave_columna
from CODIGO_FUENTE.scripts.cargar_pagos import (
    DEBE,
    EN_GARANTIA,
    PAGADO,
    SIN_COSTO,
    SIN_DEFINIR,
    armar_pago,
    cambios_a_aplicar,
    parse_factura,
    parse_pago,
)


def test_encabezados_de_pago():
    assert _clave_columna("Pago Ricardo") == "pago_tecnico"
    assert _clave_columna("Pago técnico") == "pago_tecnico"
    assert _clave_columna("Pago Raypac") == "pago_raypac"
    assert _clave_columna("N° Factura") == "n_factura"


@pytest.mark.parametrize("valor, esperado", [
    ("FACTURA 817", ("817", PAGADO)),
    ("FACTURA  498", ("498", PAGADO)),   # doble espacio, tal cual en la planilla
    (853, ("853", PAGADO)),
    ("SIN CARGO", (None, SIN_COSTO)),
    ("S/CARGO", (None, SIN_COSTO)),
    ("SC", (None, SIN_COSTO)),
    ("SIN COSTO DE MANO DE OBRA", (None, SIN_COSTO)),
    ("NO", (None, DEBE)),
    ("----", (None, DEBE)),
    ("No aplica", (None, None)),
    (None, (None, None)),
    ("   ", (None, None)),
    ("OK", (None, SIN_DEFINIR)),
    ("COSTO PRESUPUESTO", (None, SIN_DEFINIR)),
])
def test_parse_factura(valor, esperado):
    assert parse_factura(valor) == esperado


@pytest.mark.parametrize("valor, esperado", [
    ("PAGADO", PAGADO), ("pagado ", PAGADO), ("En Garantía", EN_GARANTIA),
    ("SIN COSTO", SIN_COSTO), (None, None), ("OK", SIN_DEFINIR),
])
def test_parse_pago(valor, esperado):
    assert parse_pago(valor) is esperado or parse_pago(valor) == esperado


def test_valor_desconocido_frena_la_carga():
    with pytest.raises(ValueError):
        parse_pago("QUIZAS")


def test_con_factura_raypac_pagado_y_tecnico_de_su_columna():
    ficha, serie, datos, avisos = armar_pago(
        {"ficha_n": 817, "serie": 24033723, "n_factura": "FACTURA 817", "pago_tecnico": None})
    assert (ficha, serie) == (817, "24033723")
    assert datos == {"numero_factura": "817", "pago_raypac": PAGADO}  # técnico vacío: no se toca
    assert avisos == []


def test_columna_pago_raypac_manda_sobre_la_factura():
    """Máquinas en DML: 'No aplica' en factura y el pago en su propia columna."""
    _, _, datos, _ = armar_pago({"ficha_n": 886, "serie": 24020122, "n_factura": "No aplica",
                                 "pago_raypac": "En Garantía", "pago_tecnico": "En Garantía"})
    assert datos == {"pago_raypac": EN_GARANTIA, "pago_tecnico": EN_GARANTIA}


def test_ok_queda_sin_definir_y_no_se_carga():
    _, _, datos, avisos = armar_pago({"ficha_n": 880, "serie": "1", "n_factura": "OK", "pago_tecnico": "OK"})
    assert datos == {}
    assert len(avisos) == 2 and all("sin definir" in a for a in avisos)


def test_ficha_sin_numero_se_ignora():
    assert armar_pago({"ficha_n": "A ASIGNAR", "serie": "1"})[0] is None


def test_no_pisa_lo_cargado_en_la_app():
    actual = {"numero_factura": "900", "pago_raypac": DEBE, "pago_tecnico": PAGADO}
    cambios, conflictos = cambios_a_aplicar(
        actual, {"numero_factura": "817", "pago_raypac": PAGADO, "pago_tecnico": SIN_COSTO})
    assert cambios == {"pago_raypac": PAGADO}
    assert len(conflictos) == 2


def test_lo_que_ya_esta_igual_no_cambia():
    actual = {"numero_factura": None, "pago_raypac": PAGADO, "pago_tecnico": DEBE}
    assert cambios_a_aplicar(actual, {"pago_raypac": PAGADO}) == ({}, [])
    assert cambios_a_aplicar(actual, {"numero_factura": "5"}) == ({"numero_factura": "5"}, [])
