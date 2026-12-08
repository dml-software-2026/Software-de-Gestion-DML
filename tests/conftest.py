# tests/conftest.py - configuración común de pytest
import time

import pytest

from CODIGO_FUENTE.app import app
from CODIGO_FUENTE.extensions import get_db

# #380: los tests mandan formularios armados a mano, sin el token CSRF de la
# página. Se desactiva para todos; tests/test_csrf.py lo vuelve a activar
# para probar la protección en sí.
app.config["WTF_CSRF_ENABLED"] = False


@pytest.fixture
def opcion_qa():
    """#412: crea opciones de prueba en Admin → Listas y las borra al final.

    opcion_qa("TECNICO") -> "QA Opcion 1733...-1" (el valor creado).
    opcion_qa.dar_de_baja(valor) la desactiva.
    """
    creadas = []

    def crear(lista, extra=None, activo=True):
        valor = f"QA Opcion {int(time.time() * 1000)}-{len(creadas)}"
        with app.app_context():
            db = get_db()
            db.execute(
                "INSERT INTO opciones (lista, valor, extra, activo, orden) VALUES (%s, %s, %s, %s, 999)",
                (lista, valor, extra, activo),
            )
            db.commit()
        creadas.append(valor)
        return valor

    def dar_de_baja(valor):
        """Como "Dar de baja" en Admin → Listas."""
        with app.app_context():
            db = get_db()
            db.execute("UPDATE opciones SET activo = FALSE WHERE valor = %s", (valor,))
            db.commit()

    crear.dar_de_baja = dar_de_baja
    yield crear
    if creadas:
        with app.app_context():
            db = get_db()
            db.execute("DELETE FROM opciones WHERE valor = ANY(%s)", (creadas,))
            db.commit()
