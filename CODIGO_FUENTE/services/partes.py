"""Partes del "Estado del equipo" de una ficha (#409).

La ficha guarda sus partes como filas de dml_partes (nombre_parte, estado).
Las fichas viejas pueden tener nombres de antes (CARCAZA, CUBRE FEEDWHEEL...)
o menos partes; acá se ordenan todas igual, según PARTES_EQUIPO (config.py).
"""
from CODIGO_FUENTE.config import PARTE_OTROS, PARTE_SIN_REVISAR, PARTES_EQUIPO, PARTES_NOMBRES_VIEJOS

# Ficha "abierta" para #409: todavía en reparación. No alcanza con is_closed y
# enviada_raypac_at: hay fichas viejas entregadas que nunca se marcaron
# cerradas (estado "MAQUINA ENTREGADA" sin tilde, de antes del #333), así que
# también se miran los estados finales con sus variantes viejas. Y tiene que
# tener partes cargadas: una ficha sin filas en dml_partes es de un formato
# viejo (la carga histórica usa estado_general) y queda como está.
_ESTADOS_FINALES = (
    "MÁQUINA ENTREGADA", "MAQUINA ENTREGADA", "ENTREGADA",
    "MÁQUINA LISTA PARA RETIRAR", "MAQUINA LISTA PARA RETIRAR", "FINALIZADO",
)
_ABIERTAS = (
    "f.is_closed = FALSE AND f.enviada_raypac_at IS NULL"
    " AND COALESCE(f.estado_reparacion, '') <> ALL(%(finales)s)"
    " AND EXISTS (SELECT 1 FROM dml_partes x WHERE x.ficha_id = f.id)"
)

_ORDEN = {nombre: i for i, (nombre, _col) in enumerate(PARTES_EQUIPO)}


def _posicion(nombre_parte):
    """Lugar de la parte en la lista del cliente; las desconocidas van al final,
    antes de OTROS, que siempre es la última."""
    if nombre_parte == PARTE_OTROS:
        return (2, 0)
    nombre = PARTES_NOMBRES_VIEJOS.get(nombre_parte, nombre_parte)
    if nombre in _ORDEN:
        return (0, _ORDEN[nombre])
    return (1, 0)


def ordenar_partes(partes):
    """Las filas de dml_partes en el orden de la ficha modelo del cliente."""
    return sorted(partes, key=lambda p: (_posicion(p["nombre_parte"]), p["id"]))


def actualizar_fichas_abiertas(db):
    """#409: las fichas que siguen en reparación pasan a la lista nueva de
    partes: se renombran las que cambiaron de nombre y se agregan las que
    faltan, sin revisar. Las cerradas o ya enviadas a RAYPAC quedan como se
    inspeccionaron. Dos consultas para todas las fichas juntas (en Render cada
    consulta tarda, ver #390); se puede repetir sin duplicar nada. No hace
    commit: lo hace quien la llama (migrate_db)."""
    db.execute(
        f"""UPDATE dml_partes p SET nombre_parte = r.nuevo
            FROM dml_fichas f, unnest(%(viejos)s::text[], %(nuevos)s::text[]) AS r(viejo, nuevo)
            WHERE f.id = p.ficha_id AND {_ABIERTAS} AND p.nombre_parte = r.viejo
              AND NOT EXISTS (SELECT 1 FROM dml_partes q
                              WHERE q.ficha_id = p.ficha_id AND q.nombre_parte = r.nuevo)""",
        {"viejos": list(PARTES_NOMBRES_VIEJOS), "nuevos": list(PARTES_NOMBRES_VIEJOS.values()),
         "finales": list(_ESTADOS_FINALES)},
    )
    nuevas = [nombre for nombre, _col in PARTES_EQUIPO if nombre != PARTE_OTROS]
    db.execute(
        f"""INSERT INTO dml_partes (ficha_id, nombre_parte, estado)
            SELECT f.id, n.nombre, %(sin_revisar)s
            FROM dml_fichas f CROSS JOIN unnest(%(nuevas)s::text[]) AS n(nombre)
            WHERE {_ABIERTAS}
              AND NOT EXISTS (SELECT 1 FROM dml_partes q
                              WHERE q.ficha_id = f.id AND q.nombre_parte = n.nombre)""",
        {"sin_revisar": PARTE_SIN_REVISAR, "nuevas": nuevas, "finales": list(_ESTADOS_FINALES)},
    )
