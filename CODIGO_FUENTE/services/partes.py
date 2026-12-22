"""Partes del "Estado del equipo" de una ficha (#409).

La ficha guarda sus partes como filas de dml_partes (nombre_parte, estado,
estado_ticket). #430: estado_ticket es cómo llegó la parte según el ticket y
no cambia; estado es el estado actual, el que edita el técnico.
Las fichas viejas pueden tener nombres de antes (CARCAZA, CUBRE FEEDWHEEL...)
o menos partes; acá se ordenan todas igual, según PARTES_EQUIPO (config.py).
"""
from CODIGO_FUENTE.config import (
    PARTE_OTROS,
    PARTE_SIN_REVISAR,
    PARTES_EQUIPO,
    PARTES_NOMBRES_VIEJOS,
    REPUESTO_SIN_PARTE,
)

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


def repuestos_por_parte(repuestos):
    """#431: {nombre de la parte: [repuestos]} para la columna Repuesto de la
    tabla de partes. Quedan afuera los de "Otros" (REPUESTO_SIN_PARTE) y los
    de antes del #431, que no tienen parte (NULL)."""
    por_parte = {}
    for r in repuestos:
        if r["parte"] and r["parte"] != REPUESTO_SIN_PARTE:
            por_parte.setdefault(r["parte"], []).append(r)
    return por_parte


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


def estado_de_ticket(nombre_parte, valor):
    """#430: el "Estado de ticket" de una parte, a partir de lo que se cargó en
    el ticket. Mismo criterio que usaba la ficha al crearse: OTROS es texto
    libre (vacío si no se escribió nada) y el resto, sin dato, queda sin revisar."""
    if nombre_parte == PARTE_OTROS:
        return valor or ""
    return valor or PARTE_SIN_REVISAR


def completar_estado_ticket(db):
    """#430: a las partes de fichas que ya existían les completa el "Estado de
    ticket" con lo que dice el ticket de su ficha (el estado que tenían queda
    como "Estado actual"). Busca la columna del ticket por el nombre de la
    parte, también con los nombres viejos del #409. Las fichas sin ticket (carga
    histórica) quedan sin estado de ticket. Una sola consulta; se puede repetir
    porque solo toca las que todavía no lo tienen. No hace commit."""
    columna = {nombre: col for nombre, col in PARTES_EQUIPO}
    for viejo, nuevo in PARTES_NOMBRES_VIEJOS.items():
        columna[viejo] = columna[nuevo]
    # Los nombres de columna salen de config.py, no del usuario
    casos = " ".join(f"WHEN %s THEN t.{col}::text" for col in columna.values())
    db.execute(
        f"""UPDATE dml_partes p
            SET estado_ticket = CASE WHEN p.nombre_parte = %s THEN COALESCE(x.valor, '')
                                     ELSE COALESCE(NULLIF(x.valor, ''), %s) END
            FROM (SELECT q.id, CASE q.nombre_parte {casos} END AS valor
                  FROM dml_partes q
                  JOIN dml_fichas f ON f.id = q.ficha_id
                  JOIN tickets t ON t.id = f.ticket_id
                  WHERE q.estado_ticket IS NULL) x
            WHERE x.id = p.id""",
        [PARTE_OTROS, PARTE_SIN_REVISAR, *columna.keys()],
    )
