# tests/test_envio_varias.py - #432: RAYPAC envía varias máquinas juntas con un mismo remito
import os
import time

import pytest
from werkzeug.security import generate_password_hash

import CODIGO_FUENTE.blueprints.raypac as raypac_mod
from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)


def _cliente_con_rol(role):
    """Cliente logueado con un usuario temporal del rol pedido (para los
    fixtures de abajo); el usuario y su auditoría se borran al final."""
    app.config['TESTING'] = True
    email = f"test-varias-{role.lower()}-{int(time.time() * 1000)}@qa.local"
    password = "clave-de-prueba-432"
    with app.app_context():
        db = get_db()
        user_id = db.execute(
            "INSERT INTO users (email, password_hash, nombre, role) VALUES (%s, %s, 'QA #432', %s) RETURNING id",
            (email, generate_password_hash(password), role),
        ).fetchone()['id']
        db.commit()
    with app.test_client() as client:
        client.post('/login', data={'email': email, 'password': password})
        client.user_id = user_id
        yield client
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM logs_auditoria WHERE id_usuario = %s", (user_id,))
        db.execute("DELETE FROM users WHERE id = %s", (user_id,))
        db.commit()


@pytest.fixture
def client():
    yield from _cliente_con_rol('RAYPAC')


@pytest.fixture
def client_dml():
    yield from _cliente_con_rol('DML_ST')


@pytest.fixture
def ingresos():
    """Tres ingresos RAYPAC sin freezar; se borran al final, pase o falle el test."""
    serie = f"TEST-VARIAS-{int(time.time() * 1000)}"
    ids = []
    with app.app_context():
        db = get_db()
        for i in (1, 2, 3):
            correlativo = db.execute(
                "SELECT COALESCE(MAX(numero_correlativo), 0) + 1 AS n FROM raypac_entries"
            ).fetchone()['n']
            ids.append(db.execute("""
                INSERT INTO raypac_entries
                    (numero_correlativo, tipo_solicitud, cliente, numero_serie, modelo_maquina,
                     tipo_maquina, comercial, mail_comercial, fecha_recepcion)
                VALUES (%s, 'REPARACIÓN', %s, %s, 'ITA10',
                        'A BATERIA', 'Comercial QA', 'qa@example.com', CURRENT_DATE)
                RETURNING id
            """, (correlativo, f"Cliente QA {i}", f"{serie}-{i}")).fetchone()['id'])
        db.commit()
    yield ids
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM avisos_vistos WHERE tipo = 'MAQUINA' AND ref_id = ANY(%s)", (ids,))
        db.execute("DELETE FROM raypac_entries WHERE id = ANY(%s)", (ids,))
        db.commit()


@pytest.fixture
def mails(monkeypatch):
    """Los mails que se habrían mandado: [(destinatario, asunto, html)]."""
    enviados = []
    monkeypatch.setattr(raypac_mod, "get_destinatarios", lambda tipo: ["dml@qa.local"])
    monkeypatch.setattr(raypac_mod, "send_mail",
                        lambda to, subject, html, **k: enviados.append((to, subject, html)) or True)
    return enviados


def _entries(ids):
    with app.app_context():
        return {r['id']: r for r in get_db().execute(
            "SELECT * FROM raypac_entries WHERE id = ANY(%s)", (ids,)).fetchall()}


def _enviar(client, ids, remito="4321"):
    return client.post("/raypac/freeze-varias", data={"ids": [str(i) for i in ids], "numero_remito": remito})


@necesita_db
def test_envia_varias_con_el_mismo_remito_y_un_solo_mail(client, ingresos, mails):
    juntas = ingresos[:2]
    resp = _enviar(client, juntas)
    assert resp.status_code == 302 and resp.headers['Location'].endswith('/raypac')

    entries = _entries(ingresos)
    for id_ in juntas:
        assert entries[id_]['is_frozen']
        assert entries[id_]['numero_remito'] == "00001-00004321"
        assert entries[id_]['estado_envio_equipos'] == 'ENVIADO'
    assert not entries[ingresos[2]]['is_frozen']  # la que no se tildó, igual

    # Un solo mail a DML con las dos máquinas y el link de cada una
    assert len(mails) == 1
    _to, asunto, html = mails[0]
    assert "2 máquinas" in asunto and "00001-00004321" in asunto
    for id_ in juntas:
        assert entries[id_]['numero_serie'] in html
        assert f"/raypac/{id_}" in html

    # Un registro en el historial por máquina
    with app.app_context():
        logs = get_db().execute(
            "SELECT record_id FROM logs_auditoria WHERE id_usuario = %s AND tabla_afectada = 'raypac_entries'",
            (client.user_id,)).fetchall()
    assert sorted(r['record_id'] for r in logs) == sorted(juntas)


@necesita_db
def test_remito_invalido_no_freeza_ninguna(client, ingresos, mails):
    for remito in ("", "R-4321"):
        _enviar(client, ingresos, remito)
    assert not any(e['is_frozen'] for e in _entries(ingresos).values())
    assert mails == []


@necesita_db
def test_una_ya_freezada_en_la_seleccion_no_envia_ninguna(client, ingresos, mails):
    client.post(f"/raypac/{ingresos[0]}/freeze", data={"numero_remito": "1111"})
    mails.clear()
    resp = _enviar(client, ingresos, "2222")
    entries = _entries(ingresos)
    # La ya freezada conserva su remito y las otras dos no se envían
    assert entries[ingresos[0]]['numero_remito'] == "00001-00001111"
    assert not entries[ingresos[1]]['is_frozen'] and not entries[ingresos[2]]['is_frozen']
    assert mails == []
    html = client.get(resp.headers['Location']).get_data(as_text=True)
    assert "Ya estaban freezadas" in html


@necesita_db
def test_sin_seleccion_o_ids_invalidos(client, ingresos, mails):
    _enviar(client, [])
    client.post("/raypac/freeze-varias", data={"ids": ["abc"], "numero_remito": "4321"})
    _enviar(client, [ingresos[0], 999999999])  # una que no existe: no se envía ninguna
    assert not any(e['is_frozen'] for e in _entries(ingresos).values())
    assert mails == []


@necesita_db
def test_freezado_de_una_sigue_igual(client, ingresos, mails):
    client.post(f"/raypac/{ingresos[0]}/freeze", data={"numero_remito": "4321"})
    assert _entries(ingresos)[ingresos[0]]['is_frozen']
    assert len(mails) == 1 and "Nueva máquina de RAYPAC" in mails[0][1]


@necesita_db
def test_raypac_ve_las_casillas(client, ingresos):
    html = client.get("/raypac").get_data(as_text=True)
    assert "Enviar seleccionadas" in html
    assert f'name="ids" value="{ingresos[0]}"' in html


@necesita_db
def test_dml_no_ve_las_casillas_ni_puede_enviar(client_dml, ingresos):
    assert "Enviar seleccionadas" not in client_dml.get("/raypac").get_data(as_text=True)
    _enviar(client_dml, ingresos)
    assert not any(e['is_frozen'] for e in _entries(ingresos).values())


@necesita_db
def test_las_freezadas_no_tienen_casilla(client, ingresos, mails):
    _enviar(client, [ingresos[0]])
    html = client.get("/raypac").get_data(as_text=True)
    assert f'name="ids" value="{ingresos[0]}"' not in html
    assert f'name="ids" value="{ingresos[1]}"' in html
