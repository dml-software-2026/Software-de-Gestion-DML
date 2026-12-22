# tests/test_manual_pdf.py - #429: botón "Manual de uso", un PDF por usuario
import os

import pytest
from reportlab import rl_config

from CODIGO_FUENTE.app import app  # carga el .env (load_dotenv)
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services import pdf as pdf_mod

necesita_db = pytest.mark.skipif(
    not os.getenv("DATABASE_URL"),
    reason="Falta DATABASE_URL en el entorno"
)

ARCHIVO = {"RAYPAC": "RAYPAC", "DML_ST": "TECNICO", "DML_REPUESTOS": "REPUESTOS", "ADMIN": "ADMIN"}


@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def sin_comprimir(monkeypatch):
    """PDF sin comprimir, para poder buscar texto adentro."""
    monkeypatch.setattr(rl_config, "pageCompression", 0)


def loguear_como(client, role):
    with app.app_context():
        user = get_db().execute("SELECT id FROM users WHERE role = %s ORDER BY id LIMIT 1", (role,)).fetchone()
    if not user:
        pytest.skip(f"No hay usuario con rol {role} en la base")
    with client.session_transaction() as sess:
        sess['user_id'] = user['id']


def test_sin_login_manda_al_login(client):
    r = client.get("/manual")
    assert r.status_code == 302
    assert "/login" in r.headers["Location"]


@necesita_db
@pytest.mark.parametrize("rol", list(ARCHIVO))
def test_cada_usuario_baja_su_manual(client, rol):
    loguear_como(client, rol)
    r = client.get("/manual")
    assert r.status_code == 200
    assert r.mimetype == "application/pdf"
    assert r.data.startswith(b"%PDF")
    assert f"MANUAL_DE_USO_{ARCHIVO[rol]}.pdf" in r.headers["Content-Disposition"]


@necesita_db
def test_raypac_no_puede_pedir_el_de_admin_por_la_url(client, sin_comprimir):
    loguear_como(client, "RAYPAC")
    r = client.get("/manual?rol=ADMIN&role=ADMIN")
    assert "MANUAL_DE_USO_RAYPAC.pdf" in r.headers["Content-Disposition"]
    assert b"Gu\\355a para RAYPAC" in r.data          # "Guía para RAYPAC" (í en octal)
    assert b"Gu\\355a para ADMIN" not in r.data


@necesita_db
def test_el_boton_esta_en_la_barra(client):
    loguear_como(client, "RAYPAC")
    html = client.get("/").get_data(as_text=True)
    assert 'href="/manual"' in html
    assert "Manual de uso" in html


def test_el_pdf_sale_del_md_en_el_momento(monkeypatch, sin_comprimir):
    """Un cambio en el .md aparece en el próximo PDF, sin reiniciar nada."""
    md = ("# Manual de uso\n\n## Titulo de prueba QA\n\nUn parrafo con **negrita** y Admin → Listas.\n\n"
          "1. Paso uno\n   - Detalle del paso\n2. Paso dos\n\n- Vineta\n\n"
          "| Columna A | Columna B |\n| --- | --- |\n| celda 1 | celda 2 <con> & cosas |\n")
    monkeypatch.setattr(pdf_mod, "manual_de", lambda rol: md)
    data = pdf_mod.generar_pdf_manual("RAYPAC")
    assert data.startswith(b"%PDF")
    for texto in (b"Titulo de prueba QA", b"negrita", b"Paso uno", b"Detalle del paso", b"Vineta",
                  b"Columna A", b"celda 1", b"MANUAL DE USO"):
        assert texto in data, texto


@pytest.mark.parametrize("rol", list(ARCHIVO))
def test_el_manual_real_de_cada_usuario_se_arma(rol):
    # Con el .md de verdad: que ningún renglón rompa el armado del PDF
    assert pdf_mod.generar_pdf_manual(rol).startswith(b"%PDF")
