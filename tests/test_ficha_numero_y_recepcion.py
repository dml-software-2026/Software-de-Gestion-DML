# tests/test_ficha_numero_y_recepcion.py - observaciones del cliente (REV_3):
# #407 N° de ficha al enviarla a RAYPAC, #406 "RECIBIDA POR RAYPAC", #405 campanita
import pytest

import CODIGO_FUENTE.blueprints.dml as dml_mod
from CODIGO_FUENTE.app import app
from CODIGO_FUENTE.extensions import get_db

# Fixtures compartidas con los tests de la ficha (ingreso recibido + ticket)
from tests.test_crear_ficha import (  # noqa: F401
    _fichas,
    _guardar,
    client,
    ingreso_con_ticket,
    necesita_db,
)


def _loguear_rol(client, role):
    """Cambia la sesión al primer usuario activo con ese rol."""
    with app.app_context():
        user = get_db().execute(
            "SELECT id FROM users WHERE role = %s AND is_active ORDER BY id LIMIT 1",
            (role,)).fetchone()
    assert user, f"No hay usuario con rol {role} en la base"
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']
@pytest.fixture
def sin_mails(monkeypatch):
    enviados = []
    monkeypatch.setattr(dml_mod, "send_mail",
                        lambda to, subject, html, **k: enviados.append(subject) or True)
    monkeypatch.setattr(dml_mod, "get_destinatarios", lambda tipo: [])
    return enviados


@necesita_db
def test_ficha_nueva_sin_numero_hasta_enviarla(client, ingreso_con_ticket, sin_mails):
    raypac_id, ticket_id = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha = _fichas(raypac_id)[0]
    assert ficha['numero_ficha'] is None

    # Sin número, todas las pantallas siguen andando y la muestran como "sin asignar"
    assert "sin asignar" in client.get(f"/dml/{ficha['id']}").get_data(as_text=True)
    assert client.get(f"/dml/{ficha['id']}/edit").status_code == 200
    assert "Sin asignar" in client.get("/dml").get_data(as_text=True)
    assert client.get("/tickets").status_code == 200
    vista_ticket = client.get(f"/ticket/{ficha['numero_ticket']}").get_data(as_text=True)
    assert "Pendiente de creación" not in vista_ticket  # la ficha existe, aunque sin número
    pdf = client.get(f"/dml/{ficha['id']}/pdf")
    assert pdf.status_code == 200
    assert f"FICHA_{ficha['numero_ticket']}.pdf" in pdf.headers['Content-Disposition']

    # Al enviarla a RAYPAC ("lista para retirar") recibe el próximo número
    with app.app_context():
        maximo = get_db().execute("SELECT MAX(numero_ficha) AS m FROM dml_fichas").fetchone()['m'] or 500
    _guardar(client, ficha['id'], numero_remito_salida="00001-00009999",
             diagnostico_reparacion="Cambio de cuchilla y limpieza general")
    client.post(f"/dml/{ficha['id']}/close")
    ficha = _fichas(raypac_id)[0]
    assert ficha['estado_reparacion'] == 'MÁQUINA LISTA PARA RETIRAR'
    assert ficha['numero_ficha'] == maximo + 1
    assert any(f"{maximo + 1:07d}" in asunto for asunto in sin_mails)


# --- #406: "RECIBIDA POR RAYPAC" al final del historial -------------------------

@necesita_db
def test_recepcion_raypac_agrega_recibida_al_historial(client, ingreso_con_ticket, sin_mails):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha = _fichas(raypac_id)[0]
    _guardar(client, ficha['id'], numero_remito_salida="00001-00009998",
             diagnostico_reparacion="Cambio de cuchilla y limpieza general")
    client.post(f"/dml/{ficha['id']}/close")

    _loguear_rol(client, "RAYPAC")
    client.post(f"/dml/{ficha['id']}/acuse",
                data={"fecha_entrega_cliente": "2026-12-08", "recibido_por": "Juan Pérez QA"})
    with app.app_context():
        ultimo = get_db().execute(
            "SELECT estado FROM dml_fichas_historial WHERE ficha_id = %s ORDER BY fecha DESC, id DESC LIMIT 1",
            (ficha['id'],)).fetchone()
    assert ultimo['estado'] == "RECIBIDA POR RAYPAC"
    assert _fichas(raypac_id)[0]['estado_reparacion'] == 'MÁQUINA ENTREGADA'  # el estado no cambia
    html = client.get(f"/dml/{ficha['id']}").get_data(as_text=True)
    assert "RECIBIDA POR RAYPAC" in html and "recibió Juan Pérez QA" in html


# --- #405: el técnico ve en la campanita los envíos de repuestos ----------------

def test_tecnico_ve_avisos_de_envios_de_repuestos():
    from CODIGO_FUENTE.services.avisos import tipos_de
    assert "REPUESTO" in tipos_de({"role": "DML_ST"})
