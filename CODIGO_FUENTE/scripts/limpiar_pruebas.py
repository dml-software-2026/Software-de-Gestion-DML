"""
limpiar_pruebas.py

Borra de prod los datos de prueba que el cliente cargó desde la app
después de la carga histórica del 23/11/2026 (#346). David (2026-12-18):
"lo único real es lo de la planilla"; las fichas reales que faltan
(882-887) se cargan después con cargar_historico.py.

Uso (desde la raíz del repo):
    python -m CODIGO_FUENTE.scripts.limpiar_pruebas                 # solo muestra qué borraría
    python -m CODIGO_FUENTE.scripts.limpiar_pruebas --aplicar       # borra
    python -m CODIGO_FUENTE.scripts.limpiar_pruebas --solo-estadisticas --aplicar

Sin --aplicar no escribe nada: es lo primero que hay que correr, y leer la
lista antes de seguir.

Qué borra (todo en una sola transacción: o se borra todo o nada):
- Ingresos RAYPAC creados desde --desde (por defecto 24/11/2026), con sus
  tickets y sus fichas (las fichas arrastran partes, repuestos, historial
  y estado general por ON DELETE CASCADE).
- Fichas y tickets creados desde --desde aunque su ingreso sea anterior.
- Todos los envíos de repuestos y pedidos de repuestos, con sus detalles:
  ninguno está en las planillas del cliente (los envíos anteriores al
  23/11 también son de prueba: remitos como 00001-13112026).
- Todas las alertas de stock (son de movimientos de prueba; la planilla
  de stock se carga de nuevo al final).
- Los "visto" de avisos que apuntan a lo borrado.
- El comercial "David Prueba" de la lista de comerciales.
Después recalcula estadisticas_repuestos desde los repuestos de las fichas
que quedan (hoy coincide exacto con ese cálculo).

Qué NO toca: usuarios, clientes, stock, fichas de la carga histórica
(tecnico = 'HISTORICO'), logs de auditoría ni la configuración de avisos.
Si alguna ficha a borrar es histórica, frena sin borrar nada.

--solo-estadisticas: recalcula las estadísticas y nada más. Sirve para
correrlo después de cargar las fichas 882-887, que cargar_historico.py
inserta sin pasar por la app.

No manda mails: borra directo en la base.
"""

import argparse
import os
import sys
from datetime import date

from dotenv import load_dotenv

load_dotenv()

DESDE_DEFAULT = date(2026, 11, 24)
COMERCIALES_DE_PRUEBA = ("David Prueba",)


def get_connection():
    import psycopg2

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("ERROR: DATABASE_URL no está seteada (.env o entorno).", file=sys.stderr)
        sys.exit(1)
    try:
        return psycopg2.connect(database_url)
    except psycopg2.OperationalError as e:
        print(f"ERROR: no se pudo conectar a la base de datos: {e}", file=sys.stderr)
        sys.exit(1)


def _ids(cur, sql, params=()):
    cur.execute(sql, params)
    return [r[0] for r in cur.fetchall()]


def relevar(cur, desde):
    """Qué se va a borrar. No escribe nada."""
    desde_ts = f"{desde.isoformat()} 00:00:00-03"
    ingresos = _ids(cur, "SELECT id FROM raypac_entries WHERE created_at >= %s ORDER BY id", (desde_ts,))
    fichas = _ids(cur, """
        SELECT id FROM dml_fichas
        WHERE created_at >= %s OR raypac_id = ANY(%s) ORDER BY id
    """, (desde_ts, ingresos))
    tickets = _ids(cur, """
        SELECT id FROM tickets
        WHERE created_at >= %s OR raypac_id = ANY(%s) OR ficha_id = ANY(%s) ORDER BY id
    """, (desde_ts, ingresos, fichas))
    return {
        "ingresos": ingresos,
        "fichas": fichas,
        "tickets": tickets,
        "envios": _ids(cur, "SELECT id FROM envios_repuestos ORDER BY id"),
        "pedidos": _ids(cur, "SELECT id FROM pedidos_repuestos ORDER BY id"),
        "alertas": _ids(cur, "SELECT id FROM stock_alertas ORDER BY id"),
        "comerciales": _ids(cur, "SELECT id FROM opciones WHERE lista = 'COMERCIAL' AND valor = ANY(%s)",
                            (list(COMERCIALES_DE_PRUEBA),)),
    }


def mostrar(cur, plan):
    cur.execute("""
        SELECT r.id, r.cliente, r.numero_serie, r.comercial, r.created_at::date
        FROM raypac_entries r WHERE r.id = ANY(%s) ORDER BY r.id
    """, (plan["ingresos"],))
    print(f"\nIngresos RAYPAC ({len(plan['ingresos'])}):")
    for r in cur.fetchall():
        print(f"  id {r[0]}: {r[1]} serie {r[2]} ({r[3]}, {r[4]:%d/%m/%Y})")

    cur.execute("""
        SELECT id, numero_ficha, estado_reparacion, created_at::date, tecnico
        FROM dml_fichas WHERE id = ANY(%s) ORDER BY id
    """, (plan["fichas"],))
    print(f"\nFichas ({len(plan['fichas'])}):")
    for r in cur.fetchall():
        numero = f"N° {r[1]}" if r[1] else "sin número"
        print(f"  id {r[0]}: {numero}, {r[2]} ({r[3]:%d/%m/%Y})")

    cur.execute("SELECT id, numero_ticket FROM tickets WHERE id = ANY(%s) ORDER BY id", (plan["tickets"],))
    print(f"\nTickets ({len(plan['tickets'])}): " + ", ".join(r[1] for r in cur.fetchall()))

    cur.execute("SELECT id, numero_remito, estado_envio, created_at::date FROM envios_repuestos ORDER BY id")
    print(f"\nEnvíos de repuestos ({len(plan['envios'])}):")
    for r in cur.fetchall():
        print(f"  id {r[0]}: remito {r[1]}, {r[2]} ({r[3]:%d/%m/%Y})")

    cur.execute("SELECT id, estado, created_at::date FROM pedidos_repuestos ORDER BY id")
    print(f"\nPedidos de repuestos ({len(plan['pedidos'])}):")
    for r in cur.fetchall():
        print(f"  #{r[0]}: {r[1]} ({r[2]:%d/%m/%Y})")

    print(f"\nAlertas de stock: {len(plan['alertas'])}")
    print(f"Comerciales de prueba: {', '.join(COMERCIALES_DE_PRUEBA) if plan['comerciales'] else 'ninguno'}")


def fichas_historicas(cur, fichas):
    cur.execute("SELECT numero_ficha FROM dml_fichas WHERE id = ANY(%s) AND tecnico = 'HISTORICO'", (fichas,))
    return [r[0] for r in cur.fetchall()]


def borrar(cur, plan):
    """Borra en orden: lo que apunta a algo va antes que lo apuntado."""
    cur.execute("""
        DELETE FROM avisos_vistos
        WHERE tipo IN ('PEDIDO', 'PEDIDO_ENVIADO') AND ref_id = ANY(%s)
           OR tipo = 'REPUESTO' AND ref_id = ANY(%s)
           OR tipo = 'MAQUINA' AND ref_id = ANY(%s)
    """, (plan["pedidos"], plan["envios"], plan["ingresos"]))
    # Las fichas apuntan al ticket sin cascada: se suelta antes de borrar.
    cur.execute("UPDATE dml_fichas SET ticket_id = NULL WHERE ticket_id = ANY(%s)", (plan["tickets"],))
    cur.execute("DELETE FROM dml_fichas WHERE id = ANY(%s)", (plan["fichas"],))
    cur.execute("DELETE FROM tickets WHERE id = ANY(%s)", (plan["tickets"],))
    cur.execute("DELETE FROM raypac_entries WHERE id = ANY(%s)", (plan["ingresos"],))
    cur.execute("DELETE FROM envios_repuestos WHERE id = ANY(%s)", (plan["envios"],))
    cur.execute("DELETE FROM pedidos_repuestos WHERE id = ANY(%s)", (plan["pedidos"],))
    cur.execute("DELETE FROM stock_alertas WHERE id = ANY(%s)", (plan["alertas"],))
    cur.execute("DELETE FROM opciones WHERE id = ANY(%s)", (plan["comerciales"],))


def recalcular_estadisticas(cur):
    """estadisticas_repuestos = un resumen de los repuestos de las fichas."""
    cur.execute("DELETE FROM estadisticas_repuestos")
    cur.execute("""
        INSERT INTO estadisticas_repuestos
            (codigo_repuesto, item, cantidad_utilizada, fecha_ultimo_uso, total_usos)
        SELECT r.codigo_repuesto, m.item,
               SUM(COALESCE(r.cantidad_utilizada, r.cantidad, 1)),
               MAX(r.created_at), COUNT(*)
        FROM dml_repuestos r
        JOIN matriz_repuestos m ON m.codigo_repuesto = r.codigo_repuesto
        GROUP BY r.codigo_repuesto, m.item
    """)
    return cur.rowcount


def parse_args():
    parser = argparse.ArgumentParser(description="Borra los datos de prueba de prod (#346).")
    parser.add_argument("--desde", type=date.fromisoformat, default=DESDE_DEFAULT,
                        help="fecha (AAAA-MM-DD) desde la que lo cargado en la app es prueba; por defecto 2026-11-24")
    parser.add_argument("--aplicar", action="store_true", help="borrar de verdad (sin esto solo muestra)")
    parser.add_argument("--solo-estadisticas", action="store_true", help="solo recalcular estadisticas_repuestos")
    return parser.parse_args()


def main():
    args = parse_args()
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT current_database(), current_user, inet_server_addr()")
        base, usuario, host = cur.fetchone()
        modo = "SE APLICA" if args.aplicar else "SOLO MUESTRA, no borra nada"
        print(f"[INFO] Base: '{base}' en {host or 'local'} como '{usuario}'  ({modo})")

        if args.solo_estadisticas:
            n = recalcular_estadisticas(cur)
            print(f"[INFO] Estadísticas recalculadas: {n} repuestos")
        else:
            plan = relevar(cur, args.desde)
            print(f"[INFO] Prueba = lo creado desde el {args.desde:%d/%m/%Y}")
            mostrar(cur, plan)
            historicas = fichas_historicas(cur, plan["fichas"])
            if historicas:
                print(f"\nERROR: entre las fichas a borrar hay fichas históricas {historicas}. "
                      "No se borra nada: revisar --desde.", file=sys.stderr)
                conn.rollback()
                sys.exit(1)
            borrar(cur, plan)
            n = recalcular_estadisticas(cur)
            print(f"\n[INFO] Estadísticas recalculadas: {n} repuestos")

        if args.aplicar:
            conn.commit()
            print("[OK] Cambios guardados.")
        else:
            conn.rollback()
            print("[INFO] No se guardó nada. Para borrar de verdad: --aplicar")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
