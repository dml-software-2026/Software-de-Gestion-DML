# tests/test_observaciones_rev3.py - observaciones del cliente (REV_3, 2026-12-02)
from CODIGO_FUENTE.app import app
from CODIGO_FUENTE.extensions import get_db

# Fixtures compartidas con los tests de la ficha (ingreso recibido + ticket)
from tests.test_crear_ficha import client, ingreso_con_ticket, necesita_db  # noqa: F401


def _loguear_rol(client, role):
    """Cambia la sesión al primer usuario activo con ese rol."""
    with app.app_context():
        user = get_db().execute(
            "SELECT id FROM users WHERE role = %s AND is_active ORDER BY id LIMIT 1",
            (role,)).fetchone()
    assert user, f"No hay usuario con rol {role} en la base"
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']


@necesita_db
def test_tickets_muestra_y_busca_por_cliente(client, ingreso_con_ticket):
    """#403: columna Cliente en Tickets, y el buscador también busca por cliente."""
    resp = client.get("/tickets?buscar=Cliente de Prueba QA")
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "<th>Cliente</th>" in html
    assert "Cliente de Prueba QA" in html
    assert "TK-TEST-FICHA-" in html


@necesita_db
def test_envios_raypac_ve_los_recibidos_por_defecto(client, ingreso_con_ticket):
    """#402: RAYPAC ve por defecto también lo que DML ya recibió; DML, solo lo pendiente."""
    raypac_id, _ = ingreso_con_ticket  # máquina ya RECIBIDA en DML, sin ficha
    marca = f"/raypac/{raypac_id}\""

    # DML (técnico): solo pendientes por defecto, con ?estado=todos aparece
    assert marca not in client.get("/envios").get_data(as_text=True)
    assert marca in client.get("/envios?estado=todos").get_data(as_text=True)

    _loguear_rol(client, "RAYPAC")
    assert marca in client.get("/envios").get_data(as_text=True)
    assert marca not in client.get("/envios?estado=pendientes").get_data(as_text=True)
