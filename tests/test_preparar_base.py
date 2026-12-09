# tests/test_preparar_base.py - si una migración falla, no se da por hecha
#
# En prod faltó la tabla opciones: su migración falló una vez, preparar_base()
# guardó la huella igual y no se volvió a intentar ("Nuevo ingreso" de RAYPAC
# daba Internal Server Error).
import pytest

from CODIGO_FUENTE import extensions
from CODIGO_FUENTE.app import app
from CODIGO_FUENTE.extensions import get_db, preparar_base
from CODIGO_FUENTE.services import seed

HUELLA_VIEJA = "huella-de-prueba"


def _huella_guardada(db):
    fila = db.execute("SELECT valor FROM app_meta WHERE clave = 'migraciones'").fetchone()
    return fila["valor"] if fila else None


@pytest.fixture
def huella_vieja():
    """Deja una huella vieja (como después de un deploy) y al final repone la original."""
    with app.app_context():
        db = get_db()
        db.execute("CREATE TABLE IF NOT EXISTS app_meta (clave TEXT PRIMARY KEY, valor TEXT)")
        original = _huella_guardada(db)
        db.execute(
            """INSERT INTO app_meta (clave, valor) VALUES ('migraciones', %s)
               ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor""",
            (HUELLA_VIEJA,),
        )
        db.commit()
    yield
    with app.app_context():
        db = get_db()
        if original is None:
            db.execute("DELETE FROM app_meta WHERE clave = 'migraciones'")
        else:
            db.execute("UPDATE app_meta SET valor = %s WHERE clave = 'migraciones'", (original,))
        db.commit()


def _correr(monkeypatch, fallas):
    monkeypatch.setattr(extensions, "migrate_db", lambda: list(fallas))
    monkeypatch.setattr(seed, "load_seed_data", lambda db=None: None)
    with app.app_context():
        corrio = preparar_base()
        return corrio, _huella_guardada(get_db())


def test_con_una_migracion_fallida_no_guarda_la_huella(monkeypatch, huella_vieja):
    corrio, huella = _correr(monkeypatch, ['relation "opciones" does not exist'])
    assert corrio is False
    assert huella == HUELLA_VIEJA  # el próximo arranque las vuelve a intentar


def test_sin_fallas_guarda_la_huella(monkeypatch, huella_vieja):
    corrio, huella = _correr(monkeypatch, [])
    assert corrio is True
    assert huella == extensions._huella_migraciones()
