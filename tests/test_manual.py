# tests/test_manual.py - #428: el manual se arma por usuario y ninguno trae lo de otro
import re

import pytest

from CODIGO_FUENTE.services.manual import ManualMalArmado, filtrar_manual, manual_de

NO_ADMIN = ("RAYPAC", "DML_ST", "DML_REPUESTOS")


def _titulos(texto):
    return re.findall(r"^#{2,3} (.+)$", texto, flags=re.M)


@pytest.mark.parametrize("rol", NO_ADMIN + ("ADMIN",))
def test_el_manual_de_cada_usuario_se_arma_sin_marcas(rol):
    texto = manual_de(rol)
    assert texto.startswith("# Manual de uso")
    assert "<!--" not in texto and "-->" not in texto
    assert "CÓMO ESTÁ ARMADO" not in texto
    for comun in ("Primeros pasos", "Entrar", "La campanita de novedades", "Estados de la reparación",
                  "Preguntas frecuentes"):
        assert comun in _titulos(texto)


@pytest.mark.parametrize("rol", NO_ADMIN)
def test_ningun_usuario_lee_lo_de_admin(rol):
    texto = manual_de(rol)
    assert "ADMIN" not in texto
    assert "Admin →" not in texto
    assert "Qué puede hacer cada usuario" not in texto
    assert "Guía para ADMIN" not in _titulos(texto)


def test_raypac_lee_solo_lo_suyo():
    titulos = _titulos(manual_de("RAYPAC"))
    assert "Guía para RAYPAC" in titulos
    assert "Enviar varias máquinas juntas, con un mismo remito" in titulos  # #432
    assert "El recorrido de una máquina" in titulos
    assert "Guía para el técnico de DML" not in titulos
    assert "Stock, envíos y pedidos de repuestos" not in titulos


def test_tecnico_lee_su_guia_y_la_de_stock():
    texto = manual_de("DML_ST")
    titulos = _titulos(texto)
    assert "Guía para el técnico de DML" in titulos
    assert "Cargar los repuestos de la ficha" in titulos  # #431
    assert "Stock, envíos y pedidos de repuestos" in titulos
    assert "Guía para RAYPAC" not in titulos
    assert "Estado de ticket" in texto  # #430
    assert "Fichas ST** y **Tickets** podés consultar" not in texto  # es de Repuestos


def test_repuestos_no_lee_el_recorrido_ni_las_otras_guias():
    titulos = _titulos(manual_de("DML_REPUESTOS"))
    assert "Stock, envíos y pedidos de repuestos" in titulos
    assert "El recorrido de una máquina" not in titulos
    assert "Guía para RAYPAC" not in titulos
    assert "Guía para el técnico de DML" not in titulos


def test_admin_lee_todo():
    texto = manual_de("ADMIN")
    titulos = _titulos(texto)
    for guia in ("Guía para RAYPAC", "Guía para el técnico de DML", "Guía para Repuestos de DML (y stock del técnico)",
                 "Guía para ADMIN", "Qué puede hacer cada usuario"):
        assert guia in titulos
    assert "| Sección | RAYPAC | Técnico | Repuestos |" in texto


def test_rol_desconocido():
    with pytest.raises(ValueError):
        manual_de("OTRO")


@pytest.mark.parametrize("texto", [
    "# M\n<!-- usuarios: RAYPAC -->\nhola\n",                                          # sin cerrar
    "# M\n<!-- /usuarios -->\n",                                                       # cierre sin abrir
    "# M\n<!-- usuarios: RAYPAC -->\n<!-- usuarios: ADMIN -->\n<!-- /usuarios -->\n",  # anidado
    "# M\n<!-- usuarios: TECNICO -->\nx\n<!-- /usuarios -->\n",                        # rol que no existe
])
def test_marcas_mal_puestas(texto):
    with pytest.raises(ManualMalArmado):
        filtrar_manual(texto, "RAYPAC")


def test_filtrado():
    texto = "# M\n\ncomún\n\n<!-- usuarios: RAYPAC -->\nde raypac\n<!-- /usuarios -->\n\nfin\n"
    assert filtrar_manual(texto, "RAYPAC") == "# M\n\ncomún\n\nde raypac\n\nfin\n"
    assert filtrar_manual(texto, "DML_ST") == "# M\n\ncomún\n\nfin\n"
    assert filtrar_manual(texto, "ADMIN") == "# M\n\ncomún\n\nde raypac\n\nfin\n"
