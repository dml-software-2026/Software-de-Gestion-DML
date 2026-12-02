"""Listas que ADMIN maneja desde Admin → Listas (#400, issue padre #411).

Cada lista es un conjunto de filas de la tabla `opciones` (valor + un dato
extra opcional, como el mail de un comercial). Las opciones no se borran: se
desactivan. Los registros viejos guardan el texto (comercial, mail, etc.), así
que se siguen viendo igual aunque la opción ya no esté activa.

Para sumar una lista nueva (técnicos #412, modelos #413, mano de obra #414):
agregarla a LISTAS y, si hace falta, su semilla a SEMILLAS.
"""
from CODIGO_FUENTE.extensions import get_db

COMERCIAL = "COMERCIAL"

# clave -> cómo se muestra en Admin → Listas. "extra" es el nombre del dato
# adicional (None si la lista no lo usa) y "extra_tipo" el tipo de <input>.
LISTAS = {
    COMERCIAL: {
        "nombre": "Comerciales de RAYPAC",
        "descripcion": "Desplegable \"Comercial Responsable\" del nuevo ingreso. El mail se completa solo.",
        "valor": "Nombre",
        "extra": "Mail",
        "extra_tipo": "email",
        "extra_obligatorio": True,
        "extra_unico": True,  # dos comerciales no pueden tener el mismo mail
    },
}

# Valores iniciales de cada lista (los que estaban fijos en el código). Se
# cargan solo si la lista está vacía (ver migrate_db en extensions.py).
SEMILLAS = {
    COMERCIAL: [
        ("Ezequiel Pacheco", "ezequiel.pacheco@raypac.net"),
        ("Leonardo Gastager", "leonardo.gastager@raypac.net"),
        ("Luciana Gregorio", "luciana.gregorio@raypac.net"),
        ("Luciana Paradiso", "luciana.paradiso@raypac.net"),
        ("Daniela Sofio", "daniela.sofio@raypac.net"),
        ("Hernán Rivero", "hernan.rivero@raypac.net"),
        ("Matias Chaubell", "matias.chaubell@raypac.net"),
        ("Paola Isanelli", "paola.isabelli@raypac.net"),  # sic: así figura en la planilla del cliente
        ("Romina Gamarra", "romina.gamarra@raypac.net"),
    ],
}


def opciones_de(lista, incluir_inactivas=False):
    """Filas de una lista, por orden. Por defecto solo las activas."""
    sql = "SELECT id, valor, extra, activo, orden FROM opciones WHERE lista = %s"
    if not incluir_inactivas:
        sql += " AND activo = TRUE"
    return get_db().execute(sql + " ORDER BY orden, valor", (lista,)).fetchall()


def opcion_activa(lista, valor):
    """La fila activa con ese valor, o None (para validar lo que llega de un form)."""
    if not valor:
        return None
    return get_db().execute(
        "SELECT id, valor, extra FROM opciones WHERE lista = %s AND valor = %s AND activo = TRUE",
        (lista, valor),
    ).fetchone()
