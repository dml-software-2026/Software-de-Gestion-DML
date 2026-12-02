# tests/test_listas.py - #400: Admin → Listas (tabla opciones) y comerciales del nuevo ingreso
import os
import time

import pytest

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)

PREFIJO = "QA Comercial"


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def loguear_como(client, role):
    with app.app_context():
        user = get_db().execute("SELECT id FROM users WHERE role = %s ORDER BY id LIMIT 1", (role,)).fetchone()
    if not user:
        pytest.skip(f"No hay usuario con rol {role} en la base")
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']


def consulta(sql, params=()):
    with app.app_context():
        db = get_db()
        cur = db.execute(sql, params)
        filas = cur.fetchall() if cur.description else []  # un UPDATE sin RETURNING no devuelve filas
        db.commit()
        return filas


@pytest.fixture
def nombre():
    """Nombre de comercial único; al final se borra todo lo de prueba, pase o falle el test."""
    valor = f"{PREFIJO} {int(time.time() * 1000)}"
    yield valor
    with app.app_context():
        db = get_db()
        db.execute("DELETE FROM raypac_entries WHERE numero_serie LIKE 'TEST-LISTAS-%'")
        db.execute("DELETE FROM opciones WHERE lista = 'COMERCIAL' AND valor LIKE %s", (f"{PREFIJO}%",))
        db.commit()


def crear_comercial(valor, mail="qa@raypac.net", activo=True):
    return consulta(
        """INSERT INTO opciones (lista, valor, extra, activo, orden)
           VALUES ('COMERCIAL', %s, %s, %s, 999) RETURNING id""",
        (valor, mail, activo),
    )[0]['id']


def opcion(valor):
    filas = consulta("SELECT * FROM opciones WHERE lista = 'COMERCIAL' AND valor = %s", (valor,))
    return filas[0] if filas else None


def datos_ingreso(numero_serie, comercial, **cambios):
    datos = {
        'tipo_solicitud': 'REPARACIÓN',
        'cliente': 'Cliente de Prueba QA',
        'numero_serie': numero_serie,
        'modelo_maquina': 'ITA10',
        'tipo_maquina': 'A BATERIA',
        'comercial': comercial,
        'mail_comercial': 'cualquiera@otro.com',
    }
    datos.update(cambios)
    return datos


def ingreso(numero_serie):
    filas = consulta("SELECT id, comercial, mail_comercial FROM raypac_entries WHERE numero_serie = %s",
                     (numero_serie,))
    return filas[0] if filas else None


def serie():
    return f"TEST-LISTAS-{int(time.time() * 1000)}"


@necesita_db
def test_semilla_tiene_los_comerciales_de_antes(client):
    client.get("/login")  # las migraciones (y la semilla) corren en el primer request
    assert opcion("Ezequiel Pacheco")['extra'] == "ezequiel.pacheco@raypac.net"
    assert opcion("Romina Gamarra")['extra'] == "romina.gamarra@raypac.net"


@necesita_db
@pytest.mark.parametrize("rol", ["RAYPAC", "DML_ST", "DML_REPUESTOS"])
def test_solo_admin_entra_a_listas(client, rol):
    loguear_como(client, rol)
    assert client.get("/admin/listas").status_code == 302


@necesita_db
def test_admin_agrega_un_comercial_y_aparece_en_el_ingreso(client, nombre):
    loguear_como(client, "ADMIN")
    client.post("/admin/listas/COMERCIAL/agregar", data={'valor': f"  {nombre}  ", 'extra': "nuevo@raypac.net"})
    fila = opcion(nombre)
    assert fila['extra'] == "nuevo@raypac.net" and fila['activo']
    html = client.get("/raypac/new").get_data(as_text=True)
    assert f'<option value="{nombre}" data-email="nuevo@raypac.net"' in html


@necesita_db
@pytest.mark.parametrize("valor, extra", [("", "a@raypac.net"), ("{n}", ""), ("{n}", "sin-arroba")])
def test_no_agrega_sin_nombre_o_con_mail_invalido(client, nombre, valor, extra):
    loguear_como(client, "ADMIN")
    client.post("/admin/listas/COMERCIAL/agregar", data={'valor': valor.format(n=nombre), 'extra': extra})
    assert opcion(nombre) is None


@necesita_db
def test_lista_inexistente(client):
    loguear_como(client, "ADMIN")
    respuesta = client.post("/admin/listas/NO_EXISTE/agregar", data={'valor': "X", 'extra': "x@x.com"})
    assert respuesta.status_code == 302
    assert not consulta("SELECT 1 FROM opciones WHERE lista = 'NO_EXISTE'")


@necesita_db
def test_dado_de_baja_no_aparece_ni_se_puede_elegir(client, nombre):
    id = crear_comercial(nombre)
    loguear_como(client, "ADMIN")
    client.post(f"/admin/listas/opcion/{id}/toggle")
    assert not opcion(nombre)['activo']

    loguear_como(client, "RAYPAC")
    assert f'value="{nombre}"' not in client.get("/raypac/new").get_data(as_text=True)
    numero = serie()
    client.post("/raypac/new", data=datos_ingreso(numero, nombre))
    assert ingreso(numero) is None


@necesita_db
def test_el_mail_sale_de_la_lista_no_del_formulario(client, nombre):
    crear_comercial(nombre, mail="correcto@raypac.net")
    loguear_como(client, "RAYPAC")
    numero = serie()
    client.post("/raypac/new", data=datos_ingreso(numero, nombre, mail_comercial="trucho@otro.com"))
    assert ingreso(numero)['mail_comercial'] == "correcto@raypac.net"


@necesita_db
def test_ingreso_viejo_con_comercial_dado_de_baja(client, nombre):
    crear_comercial(nombre, mail="viejo@raypac.net")
    loguear_como(client, "RAYPAC")
    numero = serie()
    client.post("/raypac/new", data=datos_ingreso(numero, nombre))
    id_ingreso = ingreso(numero)['id']
    consulta("UPDATE opciones SET activo = FALSE WHERE lista = 'COMERCIAL' AND valor = %s", (nombre,))

    # Se sigue viendo elegido, marcado como dado de baja...
    html = client.get(f"/raypac/{id_ingreso}/edit").get_data(as_text=True)
    assert f'<option value="{nombre}" data-email="viejo@raypac.net" selected>{nombre} (dado de baja)</option>' in html
    # ...y se puede guardar sin cambiarlo.
    client.post(f"/raypac/{id_ingreso}/edit", data=datos_ingreso(numero, nombre, diagnostico_ingreso="editado"))
    fila = ingreso(numero)
    assert (fila['comercial'], fila['mail_comercial']) == (nombre, "viejo@raypac.net")
    # Pero no se puede cambiar a otro dado de baja.
    otro = f"{nombre} B"
    crear_comercial(otro, activo=False)
    client.post(f"/raypac/{id_ingreso}/edit", data=datos_ingreso(numero, otro))
    assert ingreso(numero)['comercial'] == nombre


@necesita_db
def test_editar_opcion_y_no_duplicar(client, nombre):
    id = crear_comercial(nombre)
    otro = f"{nombre} B"
    crear_comercial(otro)
    loguear_como(client, "ADMIN")

    client.post(f"/admin/listas/opcion/{id}/editar", data={'valor': f"{nombre} C", 'extra': "nuevo@raypac.net"})
    assert opcion(f"{nombre} C")['extra'] == "nuevo@raypac.net"

    client.post(f"/admin/listas/opcion/{id}/editar", data={'valor': otro, 'extra': "x@raypac.net"})
    assert opcion(f"{nombre} C") is not None  # no se pisó con el nombre de otro


@necesita_db
def test_mover_cambia_el_orden(client, nombre):
    primero = crear_comercial(f"{nombre} 1")
    segundo = crear_comercial(f"{nombre} 2")
    loguear_como(client, "ADMIN")
    client.post(f"/admin/listas/opcion/{segundo}/mover", data={'direccion': "subir"})
    orden = {f['id']: f['orden'] for f in consulta(
        "SELECT id, orden FROM opciones WHERE lista = 'COMERCIAL' ORDER BY orden")}
    assert orden[segundo] < orden[primero]
    assert len(set(orden.values())) == len(orden)  # renumerada, sin empates


@necesita_db
def test_pantalla_de_listas(client, nombre):
    crear_comercial(nombre, activo=False)
    loguear_como(client, "ADMIN")
    html = client.get("/admin/listas").get_data(as_text=True)
    assert "Comerciales de RAYPAC" in html and nombre in html and "Dado de baja" in html


@necesita_db
def test_no_se_repite_el_mail_al_agregar(client, nombre):
    crear_comercial(f"{nombre} A", mail="repetido@raypac.net", activo=False)  # cuenta aunque este de baja
    loguear_como(client, "ADMIN")
    client.post("/admin/listas/COMERCIAL/agregar", data={'valor': nombre, 'extra': " REPETIDO@raypac.net "})
    assert opcion(nombre) is None


@necesita_db
def test_no_se_repite_el_mail_al_editar(client, nombre):
    crear_comercial(f"{nombre} A", mail="ocupado@raypac.net")
    id = crear_comercial(nombre, mail="propio@raypac.net")
    loguear_como(client, "ADMIN")
    client.post(f"/admin/listas/opcion/{id}/editar", data={'valor': nombre, 'extra': "Ocupado@raypac.net"})
    assert opcion(nombre)['extra'] == "propio@raypac.net"
    # Guardar con su propio mail (sin cambiarlo) si se puede
    client.post(f"/admin/listas/opcion/{id}/editar", data={'valor': f"{nombre} B", 'extra': "propio@raypac.net"})
    assert opcion(f"{nombre} B")['extra'] == "propio@raypac.net"


@necesita_db
def test_el_mail_se_guarda_en_minuscula(client, nombre):
    loguear_como(client, "ADMIN")
    client.post("/admin/listas/COMERCIAL/agregar", data={'valor': nombre, 'extra': "Mayus@RAYPAC.net"})
    assert opcion(nombre)['extra'] == "mayus@raypac.net"


@necesita_db
@pytest.mark.parametrize("url", ["/admin/listas", "/admin/notificaciones"])
def test_atras_va_a_inicio_en_pantallas_que_se_recargan(client, url):
    loguear_como(client, "ADMIN")
    assert 'id="btn-atras" data-fijo="1"' in client.get(url).get_data(as_text=True)


@necesita_db
def test_atras_del_resto_sigue_usando_el_historial(client):
    loguear_como(client, "ADMIN")
    assert 'data-fijo' not in client.get("/admin/usuarios").get_data(as_text=True)


@necesita_db
def test_semilla_tiene_los_tecnicos_de_antes(client):
    client.get("/login")  # las migraciones (y la semilla) corren en el primer request
    tecnicos = {f['valor'] for f in consulta("SELECT valor FROM opciones WHERE lista = 'TECNICO'")}
    assert {"Ricardo", "David"} <= tecnicos


@necesita_db
def test_admin_agrega_un_tecnico_sin_mail(client):
    loguear_como(client, "ADMIN")
    html = client.get("/admin/listas").get_data(as_text=True)
    assert "Técnicos de DML" in html
    nombre = f"{PREFIJO} Tecnico {int(time.time() * 1000)}"
    client.post("/admin/listas/TECNICO/agregar", data={'valor': nombre})
    fila = consulta("SELECT extra, activo FROM opciones WHERE lista = 'TECNICO' AND valor = %s", (nombre,))
    consulta("DELETE FROM opciones WHERE lista = 'TECNICO' AND valor = %s", (nombre,))
    assert fila and fila[0]['extra'] is None and fila[0]['activo']


@necesita_db
def test_una_pestana_por_lista_y_vuelve_a_la_misma(client):
    loguear_como(client, "ADMIN")
    html = client.get("/admin/listas").get_data(as_text=True)
    for clave in ("COMERCIAL", "TECNICO", "MANO_DE_OBRA", "MODELO_MAQUINA", "TIPO_MAQUINA"):
        assert f'data-bs-target="#lista-{clave}"' in html
        assert f'id="lista-{clave}" class="tab-pane' in html
    # Después de guardar vuelve con el #lista-<CLAVE> para abrir esa pestaña
    resp = client.post("/admin/listas/TECNICO/agregar", data={'valor': ""})
    assert resp.headers['Location'].endswith("#lista-TECNICO")


@necesita_db
def test_semilla_tiene_la_mano_de_obra_de_antes(client):
    client.get("/login")  # las migraciones (y la semilla) corren en el primer request
    filas = consulta("SELECT valor FROM opciones WHERE lista = 'MANO_DE_OBRA' ORDER BY orden")
    assert {"Sin cargo", "En garantía"} <= {f['valor'] for f in filas}


# --- #413: modelos y tipos de máquina ----------------------------------------

def ingreso_completo(numero, **cambios):
    return datos_ingreso(numero, "Ezequiel Pacheco", **cambios)


@necesita_db
def test_semilla_tiene_los_modelos_y_tipos_de_antes(client):
    client.get("/login")  # las migraciones (y la semilla) corren en el primer request
    modelos = [f['valor'] for f in consulta(
        "SELECT valor FROM opciones WHERE lista = 'MODELO_MAQUINA' ORDER BY orden")]
    tipos = {f['valor'] for f in consulta("SELECT valor FROM opciones WHERE lista = 'TIPO_MAQUINA'")}
    assert {"ITA10", "CT40", "CTT40"} <= set(modelos)
    assert {"A BATERIA", "MANUAL", "NEUMÁTICA"} <= tipos
    assert "OTRO" not in tipos


@necesita_db
def test_modelo_nuevo_se_ofrece_y_se_guarda(client, nombre, opcion_qa):
    modelo = opcion_qa("MODELO_MAQUINA")
    de_baja = opcion_qa("MODELO_MAQUINA", activo=False)
    loguear_como(client, "RAYPAC")
    html = client.get("/raypac/new").get_data(as_text=True)
    assert f'<option value="{modelo}"' in html
    assert de_baja not in html
    numero = serie()
    client.post("/raypac/new", data=ingreso_completo(numero, modelo_maquina=modelo))
    fila = consulta("SELECT modelo_maquina FROM raypac_entries WHERE numero_serie = %s", (numero,))
    assert fila[0]['modelo_maquina'] == modelo


@necesita_db
@pytest.mark.parametrize("campo", ["modelo_maquina", "tipo_maquina"])
def test_modelo_o_tipo_fuera_de_la_lista_no_se_guarda(client, nombre, opcion_qa, campo):
    lista = "MODELO_MAQUINA" if campo == "modelo_maquina" else "TIPO_MAQUINA"
    for valor in ("CUALQUIER COSA", opcion_qa(lista, activo=False)):
        numero = serie()
        loguear_como(client, "RAYPAC")
        client.post("/raypac/new", data=ingreso_completo(numero, **{campo: valor}))
        assert ingreso(numero) is None


@necesita_db
def test_ingreso_con_modelo_dado_de_baja_se_sigue_viendo(client, nombre, opcion_qa):
    modelo = opcion_qa("MODELO_MAQUINA")
    loguear_como(client, "RAYPAC")
    numero = serie()
    client.post("/raypac/new", data=ingreso_completo(numero, modelo_maquina=modelo))
    opcion_qa.dar_de_baja(modelo)
    html = client.get(f"/raypac/{ingreso(numero)['id']}/edit").get_data(as_text=True)
    assert f'<option value="{modelo}" selected>{modelo} (dado de baja)</option>' in html


@necesita_db
@pytest.mark.parametrize("lista, valor", [("MODELO_MAQUINA", "otra"), ("MODELO_MAQUINA", "Otra: cargador"),
                                          ("TIPO_MAQUINA", "otro")])
def test_no_se_pueden_cargar_las_opciones_fijas(client, lista, valor):
    loguear_como(client, "ADMIN")
    client.post(f"/admin/listas/{lista}/agregar", data={'valor': valor})
    assert not consulta("SELECT 1 FROM opciones WHERE lista = %s AND UPPER(valor) = UPPER(%s)", (lista, valor))


@necesita_db
def test_modelo_se_guarda_en_mayuscula(client):
    loguear_como(client, "ADMIN")
    valor = f"qa modelo {int(time.time() * 1000)}"
    client.post("/admin/listas/MODELO_MAQUINA/agregar", data={'valor': valor})
    filas = consulta("SELECT valor FROM opciones WHERE lista = 'MODELO_MAQUINA' AND UPPER(valor) = %s",
                     (valor.upper(),))
    consulta("DELETE FROM opciones WHERE lista = 'MODELO_MAQUINA' AND UPPER(valor) = %s", (valor.upper(),))
    assert [f['valor'] for f in filas] == [valor.upper()]
