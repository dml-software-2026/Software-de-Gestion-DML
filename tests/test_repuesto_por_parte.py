# tests/test_repuesto_por_parte.py - #431: cada repuesto se asigna a una parte
# al agregarlo y se ve en la tabla de partes de la ficha.
import os
import time

import pytest
from werkzeug.security import generate_password_hash

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.config import REPUESTO_SIN_PARTE
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services.partes import repuestos_por_parte

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)

# Códigos de la matriz solo para estos tests. Sin stock en DML: se agregan
# EN FALTA y no tocan el stock real.
COD_A, COD_B, COD_C = "QA431A", "QA431B", "QA431C"


def test_repuestos_por_parte_deja_afuera_otros_y_los_viejos():
    reps = [
        {"codigo_repuesto": "A", "parte": "MANGO"},
        {"codigo_repuesto": "B", "parte": "MANGO"},
        {"codigo_repuesto": "C", "parte": REPUESTO_SIN_PARTE},
        {"codigo_repuesto": "D", "parte": None},  # de antes del #431
        {"codigo_repuesto": "E", "parte": "OTROS"},  # la parte OTROS sí es una parte
    ]
    por_parte = repuestos_por_parte(reps)
    assert [r["codigo_repuesto"] for r in por_parte["MANGO"]] == ["A", "B"]
    assert [r["codigo_repuesto"] for r in por_parte["OTROS"]] == ["E"]
    assert set(por_parte) == {"MANGO", "OTROS"}


@pytest.fixture
def client():
    """Cliente logueado con un usuario DML_ST temporal; se borra al final."""
    app.config['TESTING'] = True
    email = f"test-431-{int(time.time() * 1000)}@qa.local"
    password = "clave-de-prueba-431"
    with app.app_context():
        db = get_db()
        user_id = db.execute(
            "INSERT INTO users (email, password_hash, nombre, role) VALUES (%s, %s, 'QA #431', 'DML_ST') RETURNING id",
            (email, generate_password_hash(password)),
        ).fetchone()['id']
        db.commit()
    with app.test_client() as client:
        client.post('/login', data={'email': email, 'password': password})
        yield client
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM logs_auditoria WHERE id_usuario = %s", (user_id,))
        db.execute("DELETE FROM dml_fichas_historial WHERE usuario_id = %s", (user_id,))
        db.execute("DELETE FROM users WHERE id = %s", (user_id,))
        db.commit()


@pytest.fixture
def ficha_id(client):
    """Ficha recién creada desde su ticket (con sus 24 partes) y tres repuestos
    de prueba en la matriz. Borra todo al final."""
    serie = f"TEST-431-{int(time.time() * 1000)}"
    with app.app_context():
        db = get_db()
        correlativo = db.execute(
            "SELECT COALESCE(MAX(numero_correlativo), 0) + 1 AS n FROM raypac_entries"
        ).fetchone()['n']
        raypac_id = db.execute("""
            INSERT INTO raypac_entries
                (numero_correlativo, tipo_solicitud, cliente, numero_serie, modelo_maquina,
                 tipo_maquina, comercial, mail_comercial, fecha_recepcion,
                 is_frozen, numero_remito, estado_envio_equipos)
            VALUES (%s, 'REPARACIÓN', 'Cliente de Prueba QA', %s, 'ITA10',
                    'A BATERIA', 'Comercial QA', 'qa@example.com', CURRENT_DATE,
                    TRUE, '00001-00004321', 'RECIBIDO')
            RETURNING id
        """, (correlativo, serie)).fetchone()['id']
        ticket_id = db.execute("""
            INSERT INTO tickets (numero_ticket, raypac_id, numero_serie, estado, fecha_ingreso,
                                 tecnico_responsable)
            VALUES (%s, %s, %s, 'ACTIVO', CURRENT_DATE, 'David')
            RETURNING id
        """, (f"TK-{serie}", raypac_id, serie)).fetchone()['id']
        for i, codigo in enumerate((COD_A, COD_B, COD_C)):
            db.execute("""
                INSERT INTO matriz_repuestos (numero, codigo_repuesto, item, cantidad_inicial, cantidad_actual, ubicacion)
                VALUES (%s, %s, %s, 0, 0, 'DML') ON CONFLICT (codigo_repuesto) DO NOTHING
            """, (99000 + i, codigo, f"PIEZA DE PRUEBA {codigo}"))
        db.commit()
    client.post(f"/dml/new/{raypac_id}")
    with app.app_context():
        db = get_db()
        fid = db.execute("SELECT id FROM dml_fichas WHERE raypac_id = %s", (raypac_id,)).fetchone()['id']
    yield fid
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM dml_repuestos WHERE ficha_id = %s", (fid,))
        db.execute("UPDATE tickets SET ficha_id = NULL WHERE id = %s", (ticket_id,))
        db.execute("DELETE FROM dml_partes WHERE ficha_id = %s", (fid,))
        db.execute("DELETE FROM dml_fichas_historial WHERE ficha_id = %s", (fid,))
        db.execute("DELETE FROM dml_fichas WHERE id = %s", (fid,))
        db.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
        db.execute("DELETE FROM raypac_entries WHERE id = %s", (raypac_id,))
        db.execute("DELETE FROM matriz_repuestos WHERE codigo_repuesto = ANY(%s)", ([COD_A, COD_B, COD_C],))
        db.commit()


def _agregar(client, ficha_id, codigo, parte):
    data = {"codigo_repuesto": codigo, "cantidad_utilizada": "2"}
    if parte is not None:
        data["parte"] = parte
    return client.post(f"/dml/{ficha_id}/repuestos/agregar", data=data)


def _repuestos(ficha_id):
    with app.app_context():
        return {r['codigo_repuesto']: r['parte'] for r in get_db().execute(
            "SELECT codigo_repuesto, parte FROM dml_repuestos WHERE ficha_id = %s", (ficha_id,)).fetchall()}


@necesita_db
def test_el_repuesto_se_guarda_con_su_parte_y_se_ve_en_la_tabla(client, ficha_id):
    _agregar(client, ficha_id, COD_A, "MANGO")
    _agregar(client, ficha_id, COD_B, "MANGO")
    _agregar(client, ficha_id, COD_C, REPUESTO_SIN_PARTE)
    assert _repuestos(ficha_id) == {COD_A: "MANGO", COD_B: "MANGO", COD_C: REPUESTO_SIN_PARTE}

    html = client.get(f"/dml/{ficha_id}").get_data(as_text=True)
    # La fila MANGO tiene el botón con el primer repuesto y "+1"; la mini tabla
    # lista los dos. El de "Otros" no tiene mini tabla en ninguna parte.
    assert f"PIEZA DE PRUEBA {COD_A}" in html
    assert "+1" in html
    assert html.count('class="collapse" id="repuestos-parte-') == 1
    tabla_partes = html.split("Estado del Equipo")[1].split("Diagnóstico y Observaciones")[0]
    assert COD_A in tabla_partes and COD_B in tabla_partes
    assert COD_C not in tabla_partes
    # En "Repuestos colocados" están los tres
    colocados = html.split("Repuestos Colocados")[1]
    assert COD_A in colocados and COD_B in colocados and COD_C in colocados

    # La edición muestra la misma columna
    edit = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert 'id="repuestos-parte-' in edit
    assert 'name="parte"' in edit


@necesita_db
def test_sin_parte_o_con_una_parte_que_no_es_de_la_ficha_no_se_agrega(client, ficha_id):
    _agregar(client, ficha_id, COD_A, None)
    _agregar(client, ficha_id, COD_B, "PARTE QUE NO EXISTE")
    assert _repuestos(ficha_id) == {}


@necesita_db
def test_eliminar_el_repuesto_lo_saca_de_la_tabla(client, ficha_id):
    _agregar(client, ficha_id, COD_A, "MANGO")
    with app.app_context():
        rep_id = get_db().execute(
            "SELECT id FROM dml_repuestos WHERE ficha_id = %s", (ficha_id,)).fetchone()['id']
    client.post(f"/dml/{ficha_id}/repuestos/eliminar/{rep_id}")
    html = client.get(f"/dml/{ficha_id}").get_data(as_text=True)
    assert 'id="repuestos-parte-' not in html


@necesita_db
def test_ficha_con_repuestos_viejos_sin_parte_abre_y_genera_el_pdf(client, ficha_id):
    with app.app_context():
        db = get_db()
        db.execute("""
            INSERT INTO dml_repuestos (ficha_id, codigo_repuesto, descripcion, cantidad, cantidad_utilizada)
            VALUES (%s, %s, 'REPUESTO VIEJO', 1, 1)
        """, (ficha_id, COD_A))
        db.commit()
    html = client.get(f"/dml/{ficha_id}").get_data(as_text=True)
    assert 'id="repuestos-parte-' not in html
    assert client.get(f"/dml/{ficha_id}/edit").status_code == 200
    _agregar(client, ficha_id, COD_B, "MANGO")
    resp = client.get(f"/dml/{ficha_id}/pdf")
    assert resp.status_code == 200
    assert resp.data[:4] == b"%PDF"
