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
TECNICO = "TECNICO"  # #412
MANO_DE_OBRA = "MANO_DE_OBRA"  # #414
MODELO_MAQUINA = "MODELO_MAQUINA"  # #413
TIPO_MAQUINA = "TIPO_MAQUINA"  # #413

# clave -> cómo se muestra en Admin → Listas ("pestana" = el título de su
# pestaña, #412). "extra" es el nombre del dato
# adicional (None si la lista no lo usa) y "extra_tipo" el tipo de <input>.
# "mayusculas": el valor se guarda en mayúscula. "reservados": valores que no
# se pueden cargar porque el sistema les da un uso propio (#413).
LISTAS = {
    COMERCIAL: {
        "pestana": "Comerciales",
        "nombre": "Comerciales de RAYPAC",
        "descripcion": "Desplegable \"Comercial Responsable\" del nuevo ingreso. El mail se completa solo.",
        "valor": "Nombre",
        "extra": "Mail",
        "extra_tipo": "email",
        "extra_obligatorio": True,
        "extra_unico": True,  # dos comerciales no pueden tener el mismo mail
    },
    TECNICO: {
        "pestana": "Técnicos",
        "nombre": "Técnicos de DML",
        "descripcion": "Desplegable \"Técnico responsable\" del ticket y de la ficha.",
        "valor": "Nombre",
        "extra": None,
    },
    MANO_DE_OBRA: {
        "pestana": "Mano de obra",
        "nombre": "Mano de obra",
        "descripcion": "Desplegable \"Mano de Obra\" de la ficha (opcional, una por ficha). Sale tal cual en el PDF.",
        "valor": "Opción",
        "extra": None,
    },
    MODELO_MAQUINA: {
        "pestana": "Modelos",
        "nombre": "Modelos de máquina",
        "descripcion": "Desplegable \"Modelo Máquina\" del nuevo ingreso. La opción OTRA (cargador, "
                       "batería suelta, etc.) es fija y no se puede cargar acá.",
        "valor": "Modelo",
        "extra": None,
        "mayusculas": True,
        "reservados": ("OTRA",),  # #340: tiene lógica propia en raypac_new()
    },
    TIPO_MAQUINA: {
        "pestana": "Tipos de máquina",
        "nombre": "Tipos de máquina",
        "descripcion": "Desplegable \"Tipo Máquina\" del nuevo ingreso. Con el modelo OTRA el tipo queda OTRO solo.",
        "valor": "Tipo",
        "extra": None,
        "mayusculas": True,
        "reservados": ("OTRO",),  # #340: lo pone el sistema con el modelo OTRA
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
    # #412: antes TECNICOS_ST en config.py
    TECNICO: [
        ("Ricardo", None),
        ("David", None),
    ],
    # #414: antes MANO_DE_OBRA_OPCIONES en config.py (#331). Las 5 primeras son
    # las de la ficha en papel 2026; "En garantía" la pidió David (2026-11-15).
    MANO_DE_OBRA: [
        ("Módulo reparación base (3 hs) - máquina batería o neumática", None),
        ("Módulo reparación base (3 hs) - máquina manual", None),
        ("Costo presupuesto - máquina batería o neumática", None),
        ("Costo presupuesto - máquina manual", None),
        ("Sin cargo", None),
        ("En garantía", None),
    ],
    # #413: antes fijos en raypac_form.html (los 13 modelos del Excel de David:
    # 7 ITA + 3 CT + 3 CTT, y los tipos sin el OTRO suelto, ver #340)
    MODELO_MAQUINA: [(m, None) for m in (
        "ITA10", "ITA11", "ITA12", "ITA20", "ITA21", "ITA24", "ITA25",
        "CT20", "CT25", "CT40", "CTT20", "CTT25", "CTT40",
    )],
    TIPO_MAQUINA: [
        ("A BATERIA", None),
        ("MANUAL", None),
        ("NEUMÁTICA", None),
    ],
}


def opciones_de(lista, incluir_inactivas=False):
    """Filas de una lista, por orden. Por defecto solo las activas."""
    sql = "SELECT id, valor, extra, activo, orden FROM opciones WHERE lista = %s"
    if not incluir_inactivas:
        sql += " AND activo = TRUE"
    return get_db().execute(sql + " ORDER BY orden, valor", (lista,)).fetchall()


def valores_de(lista):
    """Solo los textos de las opciones activas, por orden (para un <select> sin dato extra)."""
    return [f["valor"] for f in opciones_de(lista)]


def opcion_activa(lista, valor):
    """La fila activa con ese valor, o None (para validar lo que llega de un form)."""
    if not valor:
        return None
    return get_db().execute(
        "SELECT id, valor, extra FROM opciones WHERE lista = %s AND valor = %s AND activo = TRUE",
        (lista, valor),
    ).fetchone()
