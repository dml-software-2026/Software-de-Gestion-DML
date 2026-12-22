# tests/test_entregadas_filtros.py - #442: buscador, orden y filtro de pago en /dml/entregadas
import os

import pytest

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db

necesita_db = pytest.mark.skipif(not os.getenv("DATABASE_URL"), reason="Falta DATABASE_URL en el entorno")


@pytest.fixture(scope="module", autouse=True)
def base_migrada():
    if os.getenv("DATABASE_URL"):
        with app.test_client() as c:
            c.get("/login")


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


def loguear_como(client, role):
    with app.app_context():
        user = get_db().execute("SELECT * FROM users WHERE role = %s AND is_active ORDER BY id LIMIT 1",
                                (role,)).fetchone()
    if not user:
        pytest.skip(f"No hay usuario con rol {role} en la base")
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']


@pytest.fixture
def dos_fichas():
    """Dos fichas cerradas: una PAGADO/DEBE y otra SIN COSTO/EN GARANTÍA.
    Al final se les devuelven los valores originales."""
    with app.app_context():
        db = get_db()
        filas = db.execute("""SELECT f.id, f.numero_ficha, f.pago_raypac, f.pago_tecnico, r.numero_serie
                              FROM dml_fichas f JOIN raypac_entries r ON r.id = f.raypac_id
                              WHERE f.is_closed = TRUE AND f.numero_ficha IS NOT NULL
                              ORDER BY f.id DESC LIMIT 2""").fetchall()
        if len(filas) < 2:
            pytest.skip("Hacen falta 2 fichas cerradas")
        a, b = filas
        db.execute("UPDATE dml_fichas SET pago_raypac = 'PAGADO', pago_tecnico = 'DEBE' WHERE id = %s", (a['id'],))
        db.execute("UPDATE dml_fichas SET pago_raypac = 'SIN COSTO', pago_tecnico = 'EN GARANTÍA' WHERE id = %s",
                   (b['id'],))
        db.commit()
    yield a, b
    with app.app_context():
        db = get_db()
        for f in (a, b):
            db.execute("UPDATE dml_fichas SET pago_raypac = %s, pago_tecnico = %s WHERE id = %s",
                       (f['pago_raypac'], f['pago_tecnico'], f['id']))
        db.commit()


def ids_en(html, *fichas):
    """Qué fichas aparecen en la tabla (por la URL de su pago, única por fila)."""
    return {f['id'] for f in fichas if f'/dml/{f["id"]}/pago"' in html}


@necesita_db
def test_primera_entrada_muestra_todo(client, dos_fichas):
    loguear_como(client, "DML_ST")
    html = client.get("/dml/entregadas").get_data(as_text=True)
    assert ids_en(html, *dos_fichas) == {f['id'] for f in dos_fichas}
    assert 'name="pago_raypac"' in html and "Quitar filtros" not in html


@necesita_db
def test_excluir_pagadas(client, dos_fichas):
    a, b = dos_fichas
    loguear_como(client, "ADMIN")
    url = ("/dml/entregadas?filtrar=1&pago_raypac=DEBE&pago_raypac=SIN+COSTO&pago_raypac=EN+GARANT%C3%8DA"
           "&pago_tecnico=DEBE&pago_tecnico=PAGADO&pago_tecnico=SIN+COSTO&pago_tecnico=EN+GARANT%C3%8DA")
    assert ids_en(client.get(url).get_data(as_text=True), a, b) == {b['id']}


@necesita_db
def test_solo_las_que_deben_al_tecnico(client, dos_fichas):
    a, b = dos_fichas
    loguear_como(client, "DML_ST")
    todas_raypac = "&".join(f"pago_raypac={v}" for v in ("DEBE", "PAGADO", "SIN+COSTO", "EN+GARANT%C3%8DA"))
    html = client.get(f"/dml/entregadas?filtrar=1&{todas_raypac}&pago_tecnico=DEBE").get_data(as_text=True)
    assert ids_en(html, a, b) == {a['id']}


@necesita_db
def test_ninguna_casilla_no_muestra_nada(client, dos_fichas):
    loguear_como(client, "DML_ST")
    html = client.get("/dml/entregadas?filtrar=1").get_data(as_text=True)
    assert ids_en(html, *dos_fichas) == set()
    assert "Ninguna ficha coincide con los filtros." in html


@necesita_db
def test_buscar_por_serie_y_numero(client, dos_fichas):
    a, b = dos_fichas
    loguear_como(client, "ADMIN")
    html = client.get(f"/dml/entregadas?filtrar=1&buscar={a['numero_serie']}"
                      "&pago_raypac=DEBE&pago_raypac=PAGADO&pago_raypac=SIN+COSTO&pago_raypac=EN+GARANT%C3%8DA"
                      "&pago_tecnico=DEBE&pago_tecnico=PAGADO&pago_tecnico=SIN+COSTO&pago_tecnico=EN+GARANT%C3%8DA"
                      ).get_data(as_text=True)
    assert a['id'] in ids_en(html, a, b)


@necesita_db
def test_orden_antiguas_invierte(client):
    loguear_como(client, "ADMIN")
    recientes = client.get("/dml/entregadas").get_data(as_text=True)
    antiguas = client.get("/dml/entregadas?orden=antiguas").get_data(as_text=True)
    import re
    orden_r = re.findall(r'/dml/(\d+)/pago"', recientes)
    orden_a = re.findall(r'/dml/(\d+)/pago"', antiguas)
    assert sorted(orden_r) == sorted(orden_a) and orden_r != orden_a or len(orden_r) < 2


@necesita_db
def test_raypac_no_filtra_por_pago(client, dos_fichas):
    """RAYPAC no ve el pago (#372): ni las casillas ni el efecto de los parámetros."""
    loguear_como(client, "RAYPAC")
    html = client.get("/dml/entregadas?filtrar=1&pago_raypac=DEBE").get_data(as_text=True)
    assert 'name="pago_raypac"' not in html
    assert "Ninguna ficha coincide" not in html
