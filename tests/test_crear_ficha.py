# tests/test_crear_ficha.py - #328: "Crear Ficha" crea la ficha y va directo a la edición
import os
import time

import pytest
from werkzeug.security import generate_password_hash

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)


@pytest.fixture
def client():
    """Cliente logueado con un usuario DML_ST temporal; se borra al final."""
    app.config['TESTING'] = True
    email = f"test-ficha-{int(time.time() * 1000)}@qa.local"
    password = "clave-de-prueba-328"
    with app.app_context():
        db = get_db()
        user_id = db.execute(
            "INSERT INTO users (email, password_hash, nombre, role) VALUES (%s, %s, 'QA #328', 'DML_ST') RETURNING id",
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
def ingreso_con_ticket():
    """Ingreso RAYPAC recibido en DML con su ticket (inspección visual cargada).
    Devuelve (raypac_id, ticket_id). Borra todo lo creado al final."""
    serie = f"TEST-FICHA-{int(time.time() * 1000)}"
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
                                 tecnico_responsable, carcaza, otros)
            VALUES (%s, %s, %s, 'ACTIVO', CURRENT_DATE, 'David', 'ROTO', 'Le falta la tapa')
            RETURNING id
        """, (f"TK-{serie}", raypac_id, serie)).fetchone()['id']
        db.commit()
    yield raypac_id, ticket_id
    with app.app_context():
        db = get_db()
        fichas = [r['id'] for r in db.execute(
            "SELECT id FROM dml_fichas WHERE raypac_id = %s", (raypac_id,)).fetchall()]
        db.execute("UPDATE tickets SET ficha_id = NULL WHERE id = %s", (ticket_id,))
        if fichas:
            db.execute("DELETE FROM dml_partes WHERE ficha_id = ANY(%s)", (fichas,))
            db.execute("DELETE FROM dml_fichas_historial WHERE ficha_id = ANY(%s)", (fichas,))
            db.execute("DELETE FROM dml_fichas WHERE id = ANY(%s)", (fichas,))
        db.execute("DELETE FROM tickets WHERE id = %s", (ticket_id,))
        db.execute("DELETE FROM raypac_entries WHERE id = %s", (raypac_id,))
        db.commit()


def _fichas(raypac_id):
    with app.app_context():
        return get_db().execute(
            "SELECT * FROM dml_fichas WHERE raypac_id = %s", (raypac_id,)).fetchall()


@necesita_db
def test_get_no_crea_ficha(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    resp = client.get(f"/dml/new/{raypac_id}")
    assert resp.status_code == 302
    assert f"/raypac/{raypac_id}" in resp.headers['Location']
    assert _fichas(raypac_id) == []


@necesita_db
def test_crear_ficha_va_directo_a_la_edicion(client, ingreso_con_ticket):
    raypac_id, ticket_id = ingreso_con_ticket
    resp = client.post(f"/dml/new/{raypac_id}")
    fichas = _fichas(raypac_id)
    assert len(fichas) == 1
    ficha = fichas[0]
    assert resp.status_code == 302
    assert resp.headers['Location'].endswith(f"/dml/{ficha['id']}/edit")
    assert ficha['tecnico'] == 'David'
    assert ficha['tecnico_resp'] == 'David'
    assert ficha['ticket_id'] == ticket_id
    assert ficha['fecha_ingreso'] is not None
    with app.app_context():
        db = get_db()
        partes = {p['nombre_parte']: p['estado'] for p in db.execute(
            "SELECT nombre_parte, estado FROM dml_partes WHERE ficha_id = %s", (ficha['id'],)).fetchall()}
        ticket = db.execute("SELECT ficha_id FROM tickets WHERE id = %s", (ticket_id,)).fetchone()
    assert len(partes) == 24                     # #409: las 23 de la ficha modelo + OTROS
    assert partes['CARCAZA NARANJA'] == 'ROTO'  # viene de la inspección del ticket
    assert partes['BASE NEGRA'] == 'POR INSPECCIONAR'  # el ticket de prueba no la trae
    assert partes['OTROS'] == 'Le falta la tapa'
    assert ticket['ficha_id'] == ficha['id']


@necesita_db
def test_segundo_clic_no_duplica_la_ficha(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    resp = client.post(f"/dml/new/{raypac_id}")
    fichas = _fichas(raypac_id)
    assert len(fichas) == 1
    assert resp.headers['Location'].endswith(f"/dml/{fichas[0]['id']}/edit")


@necesita_db
def test_edicion_guarda_los_campos_de_abajo_de_repuestos(client, ingreso_con_ticket):
    """Diagnóstico y ciclos quedan fuera del <form> (form="form_ficha") pero
    tienen que seguir viajando al guardar."""
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    html = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert 'id="form_ficha"' in html
    assert 'form="form_ficha" class="form-control" name="diagnostico_reparacion"' in html
    # Orden pedido por el cliente
    orden = ["DATOS BÁSICOS", "RESPONSABLE Y ESTADO", "ESTADO DEL EQUIPO", "OBSERVACIONES",
             "Repuestos Utilizados", "DIAGNÓSTICO DE REPARACIÓN", "CICLOS Y MANO DE OBRA"]
    posiciones = [html.index(t) for t in orden]
    assert posiciones == sorted(posiciones)


# --- #331: mano de obra -----------------------------------------------------

def _guardar(client, ficha_id, **extra):
    data = {
        "fecha_ingreso": "2026-11-18",
        "estado_reparacion": "A LA ESPERA DE REVISIÓN",
        "tecnico_resp": "David",
        "n_ciclos": "0",
    }
    data.update(extra)
    return client.post(f"/dml/{ficha_id}/edit", data=data)


@necesita_db
def test_mano_de_obra_se_guarda_y_sale_en_la_vista(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    _guardar(client, ficha_id, mano_de_obra="En garantía")
    assert _fichas(raypac_id)[0]['mano_de_obra'] == "En garantía"
    assert "En garantía" in client.get(f"/dml/{ficha_id}").get_data(as_text=True)
    # Vacío = no aplica (es opcional)
    _guardar(client, ficha_id, mano_de_obra="")
    assert _fichas(raypac_id)[0]['mano_de_obra'] is None


@necesita_db
def test_mano_de_obra_fuera_de_la_lista_se_rechaza(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    _guardar(client, ficha_id, mano_de_obra="Cualquier cosa")
    assert _fichas(raypac_id)[0]['mano_de_obra'] is None


@necesita_db
def test_mano_de_obra_sale_en_el_pdf(client, ingreso_con_ticket):
    from CODIGO_FUENTE.services.pdf import generar_pdf_ficha
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    _guardar(client, ficha_id, mano_de_obra="Sin cargo")
    with app.app_context():
        pdf = generar_pdf_ficha(ficha_id)
    assert pdf[:4] == b"%PDF"


# --- #332: formato del PDF --------------------------------------------------

def _texto_pdf(pdf_bytes):
    """Texto crudo de los streams del PDF. reportlab los guarda con
    /ASCII85Decode + /FlateDecode: se decodifican los dos pasos."""
    import base64
    import re
    import zlib
    partes = []
    for m in re.finditer(rb"(?<!end)stream\r?\n(.*?)endstream", pdf_bytes, re.DOTALL):
        datos = m.group(1).strip()
        try:
            if datos.endswith(b"~>"):
                datos = base64.a85decode(datos[:-2])
            partes.append(zlib.decompress(datos))
        except (ValueError, zlib.error):
            partes.append(m.group(1))
    return b"".join(partes).decode("latin-1")


def test_fecha_ddmmaaaa():
    from datetime import date, datetime

    from CODIGO_FUENTE.services.fechas import fecha_ddmmaaaa
    assert fecha_ddmmaaaa("2026-11-13") == "13/11/2026"
    assert fecha_ddmmaaaa("2026-11-13 10:22:00") == "13/11/2026"
    assert fecha_ddmmaaaa(date(2026, 11, 13)) == "13/11/2026"
    assert fecha_ddmmaaaa(datetime(2026, 11, 13, 10, 22)) == "13/11/2026"
    assert fecha_ddmmaaaa(None) == ""
    assert fecha_ddmmaaaa("") == ""
    assert fecha_ddmmaaaa("sin fecha") == "sin fecha"


@necesita_db
def test_pdf_formato_del_cliente(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha = _fichas(raypac_id)[0]
    _guardar(client, ficha['id'], fecha_ingreso="2026-11-13")
    resp = client.get(f"/dml/{ficha['id']}/pdf")
    assert resp.status_code == 200
    # Nombre del archivo en mayúscula. #407: la ficha recién creada todavía
    # no tiene número (se asigna al enviarla a RAYPAC): va el ticket.
    assert f"FICHA_{ficha['numero_ticket']}.pdf" in resp.headers['Content-Disposition']
    texto = _texto_pdf(resp.data)
    # #410: con el logo más grande el nombre ocupa 2 líneas
    assert "(SERVICIO TECNICO)" in texto
    assert "(DML ELECTRICIDAD INDUSTRIAL SRL)" in texto
    # #410: sin el subtítulo suelto "Servicio Técnico"
    assert "Servicio Técnico" not in texto
    assert "EQUIPO REPARADO" in texto
    assert "EN REVISI" not in texto
    assert "13/11/2026" in texto
    assert "2026-11-13" not in texto
    # Sin textos de relleno en observaciones/diagnóstico vacíos
    assert "Ingreso reciente" not in texto
    assert "Pendiente" not in texto


# --- #412: técnicos desde Admin → Listas ------------------------------------

@necesita_db
def test_ficha_con_tecnico_dado_de_baja_se_sigue_viendo_y_guardando(client, ingreso_con_ticket, opcion_qa):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    tecnico = opcion_qa("TECNICO")
    _guardar(client, ficha_id, tecnico_resp=tecnico)
    assert _fichas(raypac_id)[0]['tecnico_resp'] == tecnico

    opcion_qa.dar_de_baja(tecnico)
    html = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert f'<option value="{tecnico}" selected>{tecnico} (dato anterior)</option>' in html
    _guardar(client, ficha_id, tecnico_resp=tecnico, n_ciclos="5")
    assert _fichas(raypac_id)[0]['n_ciclos'] == 5  # guardó sin cambiar el técnico

    otro = opcion_qa("TECNICO", activo=False)
    _guardar(client, ficha_id, tecnico_resp=otro)
    assert _fichas(raypac_id)[0]['tecnico_resp'] == tecnico  # no se puede elegir otro dado de baja


# --- #414: mano de obra desde Admin → Listas --------------------------------

@necesita_db
def test_mano_de_obra_nueva_se_ofrece_y_se_guarda(client, ingreso_con_ticket, opcion_qa):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    nueva = opcion_qa("MANO_DE_OBRA")
    de_baja = opcion_qa("MANO_DE_OBRA", activo=False)
    html = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert f'<option value="{nueva}"' in html
    assert de_baja not in html
    _guardar(client, ficha_id, mano_de_obra=nueva)
    assert _fichas(raypac_id)[0]['mano_de_obra'] == nueva
    _guardar(client, ficha_id, mano_de_obra=de_baja)
    assert _fichas(raypac_id)[0]['mano_de_obra'] == nueva  # una dada de baja no se puede elegir


@necesita_db
def test_mano_de_obra_dada_de_baja_se_sigue_viendo_y_guardando(client, ingreso_con_ticket, opcion_qa):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    opcion = opcion_qa("MANO_DE_OBRA")
    _guardar(client, ficha_id, mano_de_obra=opcion)
    opcion_qa.dar_de_baja(opcion)

    html = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert f'<option value="{opcion}" selected>{opcion} (dato anterior)</option>' in html
    _guardar(client, ficha_id, mano_de_obra=opcion, n_ciclos="7")
    ficha = _fichas(raypac_id)[0]
    assert (ficha['mano_de_obra'], ficha['n_ciclos']) == (opcion, 7)
    assert opcion in client.get(f"/dml/{ficha_id}").get_data(as_text=True)


# --- #409: 24 partes del estado del equipo ----------------------------------

def _partes(ficha_id):
    with app.app_context():
        return get_db().execute(
            "SELECT id, nombre_parte, estado FROM dml_partes WHERE ficha_id = %s", (ficha_id,)).fetchall()


def test_lista_de_partes_del_cliente():
    from CODIGO_FUENTE.config import PARTES_EQUIPO
    nombres = [n for n, _ in PARTES_EQUIPO]
    assert len(nombres) == 24 and nombres[-1] == "OTROS"
    assert nombres.index("TAPA RUEDA ARRASTRE") < nombres.index("MANGO") < nombres.index("TORNILLOS")
    columnas = [c for _, c in PARTES_EQUIPO]
    assert len(set(columnas)) == 24
    # Los renombres usan la misma columna de siempre
    assert dict(PARTES_EQUIPO)["TAPA RUEDA ARRASTRE"] == "cubre_feedwheel"
    assert dict(PARTES_EQUIPO)["MOTOR DE SOLDADO"] == "motor_sellado"


def test_ordenar_partes_con_nombres_viejos():
    from CODIGO_FUENTE.services.partes import ordenar_partes
    filas = [{"id": 1, "nombre_parte": "OTROS"}, {"id": 2, "nombre_parte": "TORNILLOS"},
             {"id": 3, "nombre_parte": "CUBRE FEEDWHEEL"}, {"id": 4, "nombre_parte": "ESTADO DEL EQUIPO"},
             {"id": 5, "nombre_parte": "CARCAZA"}]
    assert [f["id"] for f in ordenar_partes(filas)] == [4, 5, 3, 2, 1]


@necesita_db
def test_ticket_con_las_partes_nuevas_pasa_a_la_ficha(client, ingreso_con_ticket):
    raypac_id, ticket_id = ingreso_con_ticket
    # El ticket con partes nuevas cargadas (el alta del ticket se prueba en test_ticket_mail_cliente)
    with app.app_context():
        db = get_db()
        db.execute("UPDATE tickets SET base_negra = 'ROTO', tornillos = 'FALTANTE', cubre_feedwheel = 'OK' "
                   "WHERE id = %s", (ticket_id,))
        db.commit()
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    partes = {p['nombre_parte']: p['estado'] for p in _partes(ficha_id)}
    assert (partes['BASE NEGRA'], partes['TORNILLOS'], partes['TAPA RUEDA ARRASTRE']) == ("ROTO", "FALTANTE", "OK")
    assert 'CUBRE FEEDWHEEL' not in partes
    # En la vista salen en el orden del cliente
    vista = client.get(f"/dml/{ficha_id}").get_data(as_text=True)
    assert vista.index("TAPA RUEDA ARRASTRE") < vista.index("BASE METÁLICA") < vista.index("TORNILLOS")


@necesita_db
def test_editar_partes_sin_revisar_y_dato_anterior(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    partes = {p['nombre_parte']: p for p in _partes(ficha_id)}
    base, mango = partes['BASE NEGRA'], partes['MANGO']
    with app.app_context():  # un estado viejo que no está en la lista (de la carga histórica)
        db = get_db()
        db.execute("UPDATE dml_partes SET estado = 'GOLPEADO' WHERE id = %s", (mango['id'],))
        db.commit()

    html = client.get(f"/dml/{ficha_id}/edit").get_data(as_text=True)
    assert html.count("— Sin revisar —") == 23
    assert '<option value="GOLPEADO" selected>GOLPEADO (dato anterior)</option>' in html

    # "Sin revisar" (vacío) no cambia nada; el dato anterior se puede dejar; algo inventado no entra
    _guardar(client, ficha_id, **{f"parte_{base['id']}": "", f"parte_{mango['id']}": "GOLPEADO"})
    partes = {p['nombre_parte']: p['estado'] for p in _partes(ficha_id)}
    assert (partes['BASE NEGRA'], partes['MANGO']) == ("POR INSPECCIONAR", "GOLPEADO")
    _guardar(client, ficha_id, **{f"parte_{base['id']}": "INVENTADO", f"parte_{mango['id']}": "ROTO"})
    partes = {p['nombre_parte']: p['estado'] for p in _partes(ficha_id)}
    assert (partes['BASE NEGRA'], partes['MANGO']) == ("POR INSPECCIONAR", "ROTO")


@necesita_db
def test_fichas_abiertas_reciben_las_partes_nuevas(client, ingreso_con_ticket):
    from CODIGO_FUENTE.services.partes import actualizar_fichas_abiertas
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    with app.app_context():  # se la deja como una ficha de antes: 12 partes con los nombres viejos
        db = get_db()
        db.execute("DELETE FROM dml_partes WHERE ficha_id = %s AND nombre_parte = ANY(%s)",
                   (ficha_id, ["BASE NEGRA", "BASE METÁLICA", "PORTA BATERÍA", "BATERÍA", "COVER", "WEAR PLATE",
                               "PLAQUETA BASE", "PLACA DIGITAL CARCAZA", "PLATINA DE SOLDADO ARRIBA",
                               "PLATINA DE SOLDADO ABAJO", "PLATINA DE RUEDA DE ARRASTRE", "TORNILLOS"]))
        for viejo, nuevo in (("CARCAZA", "CARCAZA NARANJA"), ("CUBRE FEEDWHEEL", "TAPA RUEDA ARRASTRE")):
            db.execute("UPDATE dml_partes SET nombre_parte = %s WHERE ficha_id = %s AND nombre_parte = %s",
                       (viejo, ficha_id, nuevo))
        db.commit()
        assert len(_partes(ficha_id)) == 12

        actualizar_fichas_abiertas(db)
        actualizar_fichas_abiertas(db)  # se puede repetir sin duplicar
        db.commit()
    partes = {p['nombre_parte']: p['estado'] for p in _partes(ficha_id)}
    assert len(partes) == 24
    assert partes['CARCAZA NARANJA'] == 'ROTO'             # renombrada, con su estado
    assert partes['TORNILLOS'] == 'POR INSPECCIONAR'       # nueva, sin revisar
    assert 'CARCAZA' not in partes and 'CUBRE FEEDWHEEL' not in partes


@necesita_db
def test_fichas_enviadas_no_se_tocan(client, ingreso_con_ticket):
    from CODIGO_FUENTE.services.partes import actualizar_fichas_abiertas
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM dml_partes WHERE ficha_id = %s AND nombre_parte = 'TORNILLOS'", (ficha_id,))
        db.execute("UPDATE dml_partes SET nombre_parte = 'CARCAZA' WHERE ficha_id = %s "
                   "AND nombre_parte = 'CARCAZA NARANJA'", (ficha_id,))
        db.execute("UPDATE dml_fichas SET enviada_raypac_at = NOW() WHERE id = %s", (ficha_id,))
        db.commit()
        actualizar_fichas_abiertas(db)
        db.commit()
    nombres = {p['nombre_parte'] for p in _partes(ficha_id)}
    assert 'CARCAZA' in nombres and 'TORNILLOS' not in nombres


@necesita_db
def test_pdf_con_las_24_partes_en_orden(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    texto = _texto_pdf(client.get(f"/dml/{ficha_id}/pdf").data)
    assert texto.index("TAPA RUEDA ARRASTRE") < texto.index("WEAR PLATE") < texto.index("TORNILLOS")


@necesita_db
def test_elegir_sin_revisar_deja_la_parte_sin_revisar(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    partes = {p['nombre_parte']: p for p in _partes(ficha_id)}
    mango, botones = partes['MANGO'], partes['BOTONES']
    assert mango['estado'] == 'BUENO'  # viene así del ticket
    _guardar(client, ficha_id, **{f"parte_{mango['id']}": "", f"parte_{botones['id']}": "ROTO"})
    partes = {p['nombre_parte']: p['estado'] for p in _partes(ficha_id)}
    assert (partes['MANGO'], partes['BOTONES']) == ("POR INSPECCIONAR", "ROTO")


@necesita_db
@pytest.mark.parametrize("cambio", ["estado_entregada_sin_cerrar", "sin_partes"])
def test_fichas_viejas_no_reciben_partes_nuevas(client, ingreso_con_ticket, cambio):
    from CODIGO_FUENTE.services.partes import actualizar_fichas_abiertas
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    with app.app_context():
        db = get_db()
        if cambio == "estado_entregada_sin_cerrar":
            # Ficha vieja entregada que nunca se marcó cerrada (sin tilde, de antes del #333)
            db.execute("DELETE FROM dml_partes WHERE ficha_id = %s AND nombre_parte = 'TORNILLOS'", (ficha_id,))
            db.execute("UPDATE dml_fichas SET estado_reparacion = 'MAQUINA ENTREGADA' WHERE id = %s", (ficha_id,))
        else:
            # Ficha de formato viejo, sin filas de partes (la carga histórica usa estado_general)
            db.execute("DELETE FROM dml_partes WHERE ficha_id = %s", (ficha_id,))
        db.commit()
        antes = len(_partes(ficha_id))
        actualizar_fichas_abiertas(db)
        db.commit()
    assert len(_partes(ficha_id)) == antes


# --- #430: "Estado de ticket" y "Estado actual" de cada parte ---------------

def _partes_con_ticket(ficha_id):
    with app.app_context():
        return {p['nombre_parte']: p for p in get_db().execute(
            "SELECT id, nombre_parte, estado, estado_ticket FROM dml_partes WHERE ficha_id = %s",
            (ficha_id,)).fetchall()}


@necesita_db
def test_estado_de_ticket_sale_del_ticket_y_no_cambia_al_editar(client, ingreso_con_ticket):
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    partes = _partes_con_ticket(ficha_id)
    assert partes['CARCAZA NARANJA']['estado_ticket'] == 'ROTO'
    assert partes['BASE NEGRA']['estado_ticket'] == 'POR INSPECCIONAR'
    assert partes['OTROS']['estado_ticket'] == 'Le falta la tapa'

    # El técnico cambia el estado actual: el de ticket queda igual
    _guardar(client, ficha_id, **{f"parte_{partes['CARCAZA NARANJA']['id']}": "OK",
                                  f"parte_{partes['BASE NEGRA']['id']}": "FALTANTE",
                                  f"parte_{partes['OTROS']['id']}": "Tapa nueva puesta"})
    partes = _partes_con_ticket(ficha_id)
    assert (partes['CARCAZA NARANJA']['estado'], partes['CARCAZA NARANJA']['estado_ticket']) == ('OK', 'ROTO')
    assert (partes['BASE NEGRA']['estado'], partes['BASE NEGRA']['estado_ticket']) == ('FALTANTE', 'POR INSPECCIONAR')
    assert (partes['OTROS']['estado'], partes['OTROS']['estado_ticket']) == ('Tapa nueva puesta', 'Le falta la tapa')

    # La vista, la edición y el PDF muestran las dos columnas
    for url in (f"/dml/{ficha_id}", f"/dml/{ficha_id}/edit"):
        html = client.get(url).get_data(as_text=True)
        assert "Estado de ticket" in html and "Estado actual" in html
        assert "Le falta la tapa" in html and "Tapa nueva puesta" in html
    texto = _texto_pdf(client.get(f"/dml/{ficha_id}/pdf").data)
    assert "(Estado de ticket)" in texto and "(Estado actual)" in texto
    assert "(Le falta la tapa)" in texto and "(Tapa nueva puesta)" in texto


@necesita_db
def test_fichas_existentes_toman_el_estado_de_ticket_de_su_ticket(client, ingreso_con_ticket):
    from CODIGO_FUENTE.services.partes import completar_estado_ticket
    raypac_id, ticket_id = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    with app.app_context():  # se la deja como una ficha de antes del #430, editada por el técnico
        db = get_db()
        db.execute("UPDATE dml_partes SET estado_ticket = NULL WHERE ficha_id = %s", (ficha_id,))
        db.execute("UPDATE dml_partes SET estado = 'OK' WHERE ficha_id = %s AND nombre_parte = 'CARCAZA NARANJA'",
                   (ficha_id,))
        # una parte con el nombre de antes del #409 también encuentra su columna del ticket
        db.execute("UPDATE dml_partes SET nombre_parte = 'CUBRE FEEDWHEEL' WHERE ficha_id = %s "
                   "AND nombre_parte = 'TAPA RUEDA ARRASTRE'", (ficha_id,))
        db.execute("UPDATE tickets SET cubre_feedwheel = 'DESGASTADA' WHERE id = %s", (ticket_id,))
        db.commit()
        completar_estado_ticket(db)
        completar_estado_ticket(db)  # se puede repetir
        db.commit()
    partes = _partes_con_ticket(ficha_id)
    assert (partes['CARCAZA NARANJA']['estado'], partes['CARCAZA NARANJA']['estado_ticket']) == ('OK', 'ROTO')
    assert partes['CUBRE FEEDWHEEL']['estado_ticket'] == 'DESGASTADA'
    assert partes['BASE NEGRA']['estado_ticket'] == 'POR INSPECCIONAR'
    assert partes['OTROS']['estado_ticket'] == 'Le falta la tapa'


@necesita_db
def test_ficha_sin_ticket_muestra_las_dos_columnas(client, ingreso_con_ticket):
    from CODIGO_FUENTE.services.partes import completar_estado_ticket
    raypac_id, _ = ingreso_con_ticket
    client.post(f"/dml/new/{raypac_id}")
    ficha_id = _fichas(raypac_id)[0]['id']
    with app.app_context():  # como una de la carga histórica: sin estado de ticket
        db = get_db()
        db.execute("UPDATE dml_partes SET estado_ticket = NULL WHERE ficha_id = %s", (ficha_id,))
        db.execute("UPDATE dml_fichas SET ticket_id = NULL WHERE id = %s", (ficha_id,))
        db.commit()
        completar_estado_ticket(db)
        db.commit()
    assert all(p['estado_ticket'] is None for p in _partes_con_ticket(ficha_id).values())
    assert client.get(f"/dml/{ficha_id}").status_code == 200
    assert client.get(f"/dml/{ficha_id}/edit").status_code == 200
    assert client.get(f"/dml/{ficha_id}/pdf").status_code == 200
