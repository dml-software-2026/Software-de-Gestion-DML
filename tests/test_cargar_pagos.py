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
    leer_pagos,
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
    ("----", (None, SIN_COSTO)),
    ("No aplica", (None, None)),
    (None, (None, None)),
    ("   ", (None, None)),
    ("OK", (None, PAGADO)),               # "OK en Facturar es que está paga" (David)
    ("COSTO PRESUPUESTO", (None, PAGADO)),
])
def test_parse_factura(valor, esperado):
    assert parse_factura(valor) == esperado


@pytest.mark.parametrize("valor, esperado", [
    ("PAGADO", PAGADO), ("pagado ", PAGADO), ("En Garantía", EN_GARANTIA),
    ("SIN COSTO", SIN_COSTO), (None, None), ("OK", PAGADO),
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


def test_valor_sin_definir_no_se_carga(monkeypatch):
    monkeypatch.setattr("CODIGO_FUENTE.scripts.cargar_pagos.VALORES_SIN_DEFINIR", {"a consultar"})
    _, _, datos, avisos = armar_pago({"ficha_n": 880, "serie": "1", "n_factura": "A CONSULTAR",
                                      "pago_tecnico": "PAGADO"})
    assert datos == {"pago_tecnico": PAGADO}
    assert parse_pago("A CONSULTAR") is SIN_DEFINIR
    assert len(avisos) == 1 and "sin definir" in avisos[0]


def _planilla(path, filas, combinar=()):
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Total"
    ws.append(["SERVICE DML"])
    ws.append(["Ficha N°", "Serie", "Repuestos", "N° factura", "Pago Ricardo"])
    for fila in filas:
        ws.append(fila)
    for rango in combinar:
        ws.merge_cells(rango)
    wb.save(path)
    return str(path)


def test_celdas_combinadas_llegan_a_todas_las_fichas(tmp_path):
    """En la planilla real "FACTURA 496" / "PAGADO" abarcan de la 562 a la 569."""
    path = _planilla(tmp_path / "p.xlsx",
                     [[561, "S1", "Última máquina de Carlos", None, None],
                      [562, "S2", None, "FACTURA 496", "PAGADO"], [563, "S3", None, None, None],
                      [564, "S4", None, None, None]],
                     combinar=["C3:E3", "D4:D6", "E4:E6"])  # la nota tapa Repuestos -> Pago Ricardo
    pagos = leer_pagos([path])
    assert pagos[561][3] == {}  # combinada horizontal (nota): no se toma como factura
    for n in (562, 563, 564):
        assert pagos[n][3] == {"numero_factura": "496", "pago_raypac": PAGADO, "pago_tecnico": PAGADO}


def test_segunda_planilla_pisa_solo_lo_que_trae(tmp_path):
    reparacion = _planilla(tmp_path / "r.xlsx", [[886, "S6", None, "OK", "OK"], [887, "S7", None, "OK", "OK"]])
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["N° Ficha", "N° serie", "N° Factura", "Pago Raypac", "Pago técnico"])
    ws.append([886, "S6", "No aplica", "En Garantía", "En Garantía"])
    ws.append([887, "S7", None, None, None])
    ws.append(["A ASIGNAR", "S8", None, None, None])
    wb.save(tmp_path / "m.xlsx")
    pagos = leer_pagos([reparacion, str(tmp_path / "m.xlsx")])
    assert pagos[886][3] == {"pago_raypac": EN_GARANTIA, "pago_tecnico": EN_GARANTIA}
    assert pagos[887][3] == {"pago_raypac": PAGADO, "pago_tecnico": PAGADO}
    assert set(pagos) == {886, 887}


def test_sin_cargo_en_facturar_manda_sobre_la_factura_del_lote():
    """568: Facturar 'SIN CARGO' dentro del bloque de FACTURA 496."""
    _, _, datos, _ = armar_pago({"ficha_n": 568, "serie": "1", "facturar": "SIN CARGO",
                                 "n_factura": "FACTURA 496", "pago_tecnico": "PAGADO"})
    assert datos == {"pago_raypac": SIN_COSTO, "pago_tecnico": PAGADO}
    _, _, datos, _ = armar_pago({"ficha_n": 569, "serie": "1", "facturar": "OK + 2 HORAS ADICIONAL",
                                 "n_factura": "FACTURA 496", "pago_tecnico": "PAGADO"})
    assert datos == {"numero_factura": "496", "pago_raypac": PAGADO, "pago_tecnico": PAGADO}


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


def test_588_guiones_es_sin_costo_en_los_dos_pagos():
    """588 (RAYPAC): Facturar 'SIN CARGO', N° factura y Pago Ricardo '----'."""
    _, _, datos, _ = armar_pago({"ficha_n": 588, "serie": "1", "facturar": "SIN CARGO",
                                 "n_factura": "----", "pago_tecnico": "----"})
    assert datos == {"pago_raypac": SIN_COSTO, "pago_tecnico": SIN_COSTO}
