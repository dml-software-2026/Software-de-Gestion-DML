# tests/test_alerta_stock.py - #426: el mail de stock bajo sale con 2, con 1 y con 0 unidades
import os
import time

import pytest

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services import stock as stock_mod

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)


@pytest.fixture
def mails(monkeypatch):
    """Simula el envío: guarda (destinatario, asunto, cuerpo) en vez de mandar nada."""
    enviados = []
    monkeypatch.setattr(stock_mod, "get_destinatarios", lambda tipo: [f"{tipo.lower()}@dml.test"])
    monkeypatch.setattr(stock_mod, "send_mail",
                        lambda to, subject, html, **k: enviados.append((to, subject, html)) or True)
    return enviados


@pytest.fixture
def repuesto():
    """Repuesto de prueba en DML; se borra al final con sus alertas."""
    codigo = f"TEST-ALERTA-{int(time.time() * 1000)}"
    with app.app_context():
        db = get_db()
        numero = db.execute("SELECT MAX(numero) AS max FROM matriz_repuestos").fetchone()['max'] or 0
        db.execute("""
            INSERT INTO matriz_repuestos (numero, codigo_repuesto, item, cantidad_inicial, cantidad_actual, ubicacion)
            VALUES (%s, %s, 'Repuesto de prueba alerta', 0, 0, 'DML')
        """, (numero + 1, codigo))
        db.execute("INSERT INTO stock_ubicaciones (codigo_repuesto, ubicacion, cantidad) VALUES (%s, 'DML', 3)",
                   (codigo,))
        db.commit()
    yield codigo
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM stock_alertas WHERE codigo_repuesto = %s", (codigo,))
        db.execute("DELETE FROM stock_ubicaciones WHERE codigo_repuesto = %s", (codigo,))
        db.execute("DELETE FROM matriz_repuestos WHERE codigo_repuesto = %s", (codigo,))
        db.commit()


def dejar_en(codigo, cantidad, cantidad_anterior):
    """Pone el stock en `cantidad` y corre la verificación, como después de un movimiento."""
    with app.app_context():
        db = get_db()
        db.execute("UPDATE stock_ubicaciones SET cantidad = %s WHERE codigo_repuesto = %s AND ubicacion = 'DML'",
                   (cantidad, codigo))
        db.commit()
        return stock_mod.verificar_alerta_stock(codigo, "DML", cantidad_anterior=cantidad_anterior)


def alertas(codigo):
    with app.app_context():
        return [r['nivel_alerta'] for r in get_db().execute(
            "SELECT nivel_alerta FROM stock_alertas WHERE codigo_repuesto = %s ORDER BY id", (codigo,)).fetchall()]


@necesita_db
def test_de_3_a_2_manda_pocos_repuestos(mails, repuesto):
    assert dejar_en(repuesto, 2, 3) == "AMARILLO"
    assert len(mails) == 1
    to, _, cuerpo = mails[0]
    assert to == "stock_bajo@dml.test"
    assert "Pocos repuestos disponibles" in cuerpo
    assert alertas(repuesto) == ["AMARILLO"]


@necesita_db
def test_de_2_a_1_manda_ultimo_repuesto(mails, repuesto):
    dejar_en(repuesto, 2, 3)
    assert dejar_en(repuesto, 1, 2) == "NARANJA"
    assert "Último repuesto disponible" in mails[-1][2]
    assert alertas(repuesto) == ["AMARILLO", "NARANJA"]


@necesita_db
@pytest.mark.parametrize("anterior", [2, 1])
def test_queda_en_2_sin_bajar_de_nivel_no_repite(mails, repuesto, anterior):
    # Ajuste que deja 2 sin bajar de nivel (2 -> 2) o que sube (1 -> 2): no sale mail
    assert dejar_en(repuesto, 2, anterior) is None
    assert mails == []
    assert alertas(repuesto) == []


@necesita_db
def test_con_3_o_mas_no_avisa(mails, repuesto):
    assert dejar_en(repuesto, 3, 5) is None
    assert mails == []
