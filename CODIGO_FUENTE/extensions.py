import hashlib
import os
import sys
import threading
import time

import psycopg2
from flask import current_app, g
from psycopg2.extras import RealDictCursor, execute_values


class PgConnection:
    """
    Wrapper fino sobre la conexión de psycopg2 que imita la API de
    sqlite3.Connection (db.execute(...), db.commit(), etc.) para minimizar
    los cambios necesarios en blueprints/services que ya llaman
    db.execute(...) directamente en todo el proyecto.

    OJO: las queries en esos archivos todavía usan placeholders `?` (estilo
    sqlite3). Con psycopg2 hay que pasar `%s`. Eso queda pendiente de otra
    sesión (auth.py, seed.py, scripts/*.py, etc.) — este wrapper no lo
    soluciona mágicamente, solo evita tener que tocar la forma en que se
    LLAMA a db.execute().
    """

    def __init__(self, conn):
        self._conn = conn
        self._usada = False

    def execute(self, query, params=None):
        try:
            cur = self._conn.cursor(cursor_factory=RealDictCursor)
            cur.execute(query, params)
        except (psycopg2.OperationalError, psycopg2.InterfaceError):
            # #244: la conexión viene reusada del pool y pudo haberse cortado
            # mientras estaba guardada. Si es la primera consulta del request
            # no se hizo nada todavía, así que es seguro abrir otra y repetir.
            if self._usada or not self._conn.closed:
                raise
            self._conn = _conectar()
            cur = self._conn.cursor(cursor_factory=RealDictCursor)
            cur.execute(query, params)
        self._usada = True
        return cur

    def executescript(self, script):
        # psycopg2 permite mandar varios statements separados por ';' en un
        # solo execute() siempre que no se usen parámetros (%s).
        cur = self._conn.cursor()
        cur.execute(script)
        cur.close()

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def cursor(self, *args, **kwargs):
        return self._conn.cursor(*args, **kwargs)

    def __getattr__(self, name):
        # Delega cualquier otro atributo/método a la conexión real de psycopg2
        return getattr(self._conn, name)


# #244: pool de conexiones. Antes se abría una conexión nueva a la base en
# cada request y se cerraba al terminar - con Render en Oregon y Supabase en
# São Paulo, abrir una conexión (TCP + cifrado + login a Postgres) tarda más
# de 1 s. Ahora, al terminar el request, la conexión se guarda y el próximo
# la reusa.
#
# Pool propio en vez de psycopg2.pool: el de psycopg2 solo guarda tantas
# conexiones como su mínimo (y las abre todas de entrada), y si se llena
# tira error en vez de abrir una más.
_libres = []  # [(conexión, momento en que se devolvió)]
_libres_lock = threading.Lock()
_MAX_LIBRES = 5
# Una conexión que estuvo guardada más que esto se prueba con un SELECT 1
# antes de usarla: Supabase o la red pueden haberla cortado mientras tanto.
_PING_SI_QUIETA_SEG = 60


def _conectar():
    return psycopg2.connect(
        current_app.config["DATABASE_URL"],
        # Avisos del sistema operativo para detectar conexiones muertas en
        # vez de quedarse esperando.
        keepalives=1, keepalives_idle=30, keepalives_interval=10, keepalives_count=3,
    )


def _conexion_sana(conn, devuelta):
    if conn.closed:
        return False
    if time.monotonic() - devuelta < _PING_SI_QUIETA_SEG:
        return True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
        conn.rollback()
        return True
    except psycopg2.Error:
        return False


def _tomar_conexion():
    while True:
        with _libres_lock:
            if not _libres:
                break
            conn, devuelta = _libres.pop()
        if _conexion_sana(conn, devuelta):
            return conn
        try:
            conn.close()
        except psycopg2.Error:
            pass
    return _conectar()


def _devolver_conexion(conn):
    try:
        if not conn.closed:
            # Igual que antes al cerrar la conexión: lo que no se commiteó se
            # descarta, y no queda una transacción abierta para el próximo.
            conn.rollback()
    except psycopg2.Error:
        pass
    if not conn.closed:
        with _libres_lock:
            if len(_libres) < _MAX_LIBRES:
                _libres.append((conn, time.monotonic()))
                return
    try:
        conn.close()
    except psycopg2.Error:
        pass


def get_db():
    if "db" not in g:
        g.db = PgConnection(_tomar_conexion())
    return g.db


def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        _devolver_conexion(db._conn)


def _columnas_de(db, tabla):
    """Reemplazo de PRAGMA table_info(tabla) usando information_schema."""
    cur = db.execute(
        """
        SELECT column_name FROM information_schema.columns
        WHERE table_name = %s
        """,
        (tabla,),
    )
    return [row["column_name"] for row in cur.fetchall()]


def migrate_db():
    """Ejecuta migraciones de esquema necesarias.

    Devuelve la lista de errores de las migraciones que fallaron (vacía si
    salieron todas). Cada bloque atrapa su propio error para que el resto
    siga corriendo, pero preparar_base() necesita saber si hubo alguno
    para no darlas por hechas.
    """
    fallas = []
    db = get_db()
    try:
        columns = _columnas_de(db, "dml_repuestos")

        if "cantidad_utilizada" not in columns:
            db.execute("ALTER TABLE dml_repuestos ADD COLUMN IF NOT EXISTS cantidad_utilizada INTEGER DEFAULT 1")
            db.commit()

        if "estado_repuesto" not in columns:
            db.execute("ALTER TABLE dml_repuestos ADD COLUMN IF NOT EXISTS estado_repuesto TEXT DEFAULT 'INSPECCIONADO'")
            db.commit()

        columns_stock = _columnas_de(db, "stock_ubicaciones")

        if "codigo_ubicacion_fisica" not in columns_stock:
            db.execute("ALTER TABLE stock_ubicaciones ADD COLUMN IF NOT EXISTS codigo_ubicacion_fisica TEXT DEFAULT 'SIN UBICACIÓN'")
            db.commit()
            print("[MIGRATION] Agregada columna codigo_ubicacion_fisica a stock_ubicaciones")

        # #309: dejar todas las ubicaciones físicas con el mismo formato que
        # guarda la app (ej. "E05 -F04 " -> "E05-F04"). Las cargadas por CSV
        # antes del #309 venían con espacios sueltos. Idempotente: solo
        # actualiza las que cambian; las que no son un código (ej. "USO
        # TALLER") quedan igual.
        from CODIGO_FUENTE.services.ubicacion_fisica import normalizar_ubicacion_fisica
        filas_ubicacion = db.execute(
            "SELECT id, codigo_ubicacion_fisica FROM stock_ubicaciones WHERE codigo_ubicacion_fisica IS NOT NULL"
        ).fetchall()
        cambios_ubicacion = [
            (normalizar_ubicacion_fisica(f["codigo_ubicacion_fisica"]), f["id"])
            for f in filas_ubicacion
            if normalizar_ubicacion_fisica(f["codigo_ubicacion_fisica"]) != f["codigo_ubicacion_fisica"]
        ]
        # Un solo UPDATE para todas: antes era uno por fila, y en prod (cientos
        # de filas, base lejos de Render) pasaba los 120 s del timeout de
        # gunicorn -> el worker moría, la migración se deshacía y la app
        # quedaba caída reintentándola en cada request (2026-11-23).
        if cambios_ubicacion:
            execute_values(
                db.cursor(),
                """UPDATE stock_ubicaciones AS s SET codigo_ubicacion_fisica = v.valor
                   FROM (VALUES %s) AS v(valor, id) WHERE s.id = v.id""",
                cambios_ubicacion,
                page_size=1000,
            )
            db.commit()
            print(f"[MIGRATION] Normalizadas {len(cambios_ubicacion)} ubicaciones físicas (#309)")

        # NOTA: las tablas tickets, ticket_historial, stock_alertas,
        # estadisticas_repuestos y freezing_log ya NO se crean acá.
        # Esos CREATE TABLE quedaron cubiertos por schema-postgre.sql,
        # que ya fue corrido en el SQL Editor de Supabase. Mantenerlos
        # acá duplicados era redundante y una segunda fuente de verdad
        # del schema que se podía desincronizar de Supabase con el tiempo.

        db.commit()
        print("[MIGRATIONS] Completadas exitosamente")
    except Exception as e:
        fallas.append(str(e))
        print(f"Error en migraciones: {e}")
        db.rollback()

    # Migración: Agregar campos contacto_cliente y email_cliente a raypac_entries
    try:
        print("[MIGRATION] Verificando campos contacto_cliente y email_cliente...")
        column_names = _columnas_de(db, "raypac_entries")

        if "contacto_cliente" not in column_names:
            db.execute("ALTER TABLE raypac_entries ADD COLUMN IF NOT EXISTS contacto_cliente TEXT")
            print("[MIGRATION] ✅ Columna contacto_cliente agregada")

        if "email_cliente" not in column_names:
            db.execute("ALTER TABLE raypac_entries ADD COLUMN IF NOT EXISTS email_cliente TEXT")
            print("[MIGRATION] ✅ Columna email_cliente agregada")

        db.commit()
        print("[MIGRATION] ✅ Campos de contacto cliente verificados")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando campos de contacto: {e}")
        db.rollback()

    # Migración: Agregar numero_correlativo a raypac_entries
    # (raypac_new() en blueprints/raypac.py lee/escribe esta columna para
    # numerar los ingresos de forma correlativa arrancando en 1, pero nunca
    # tuvo migración en Postgres — solo existía en el schema.sql viejo de
    # SQLite. Sin esto, guardar un ingreso nuevo tira excepción.)
    try:
        print("[MIGRATION] Verificando campo numero_correlativo...")
        column_names = _columnas_de(db, "raypac_entries")

        if "numero_correlativo" not in column_names:
            db.execute("ALTER TABLE raypac_entries ADD COLUMN IF NOT EXISTS numero_correlativo INTEGER")
            print("[MIGRATION] ✅ Columna numero_correlativo agregada")

        db.commit()
        print("[MIGRATION] ✅ Campo numero_correlativo verificado")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando numero_correlativo: {e}")
        db.rollback()

    # Migración: Tabla clientes (catálogo con autoaprendizaje, RF03 del #54)
    try:
        print("[MIGRATION] Verificando tabla clientes...")
        db.execute("""
            CREATE TABLE IF NOT EXISTS clientes (
                id SERIAL PRIMARY KEY,
                nombre TEXT NOT NULL UNIQUE,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Semilla: clientes existentes al momento de armar el desplegable
        # (planilla "CAMPOS DE INGRESO DML" compartida por David). Los
        # nuevos que se carguen desde el form quedan guardados acá mismo
        # vía autoaprendizaje (ver _registrar_cliente_si_corresponde en
        # blueprints/raypac.py), ON CONFLICT DO NOTHING los deja
        # re-ejecutar sin duplicar.
        clientes_iniciales = [
            "ABBOTT", "ALUAR", "ANDREANI", "BAYER", "Cartocor", "CASTELLI",
            "CONARCO", "CYKLOP", "DERIPLOM", "EGGER", "FAMIQ", "FLAMIA",
            "GEMEZ", "GENERAL PLASTICS", "HENKEL ARG.", "HIDRO ARG",
            "HILADOS S.A.", "ILVA", "INDUSTRIAS LEAR", "JL", "LA ELENENSE",
            "LA MORALEJA", "M.DON DAVID", "MABXINCE", "MECALUX", "MESUCAN",
            "NUTRIN", "ONTEC FORTINOX", "PILKINTON", "PLUDEL", "RAYPAC",
            "SADEPAN", "SEDAPIC", "SOTIC", "STEL S.A.", "TIGRE ARG.",
            "TIGRE ARGENTINA", "VIDRIERIA ARG.", "VITOPEL",
        ]
        # Una sola consulta para los 39 (antes era un INSERT por cliente).
        execute_values(
            db.cursor(),
            "INSERT INTO clientes (nombre) VALUES %s ON CONFLICT (nombre) DO NOTHING",
            [(nombre,) for nombre in clientes_iniciales],
        )

        db.commit()
        print("[MIGRATION] ✅ Tabla clientes verificada y semilla cargada")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando tabla clientes: {e}")
        db.rollback()

    # Migración: Tabla opciones (#400/#411): listas que ADMIN maneja desde
    # Admin → Listas (comerciales, y después técnicos, modelos, etc.).
    try:
        print("[MIGRATION] Verificando tabla opciones...")
        db.execute("""
            CREATE TABLE IF NOT EXISTS opciones (
                id SERIAL PRIMARY KEY,
                lista TEXT NOT NULL,
                valor TEXT NOT NULL,
                extra TEXT,
                activo BOOLEAN NOT NULL DEFAULT TRUE,
                orden INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (lista, valor)
            )
        """)
        # Semilla solo si la lista está vacía: si ADMIN después renombra o da
        # de baja a alguien, no vuelve a aparecer en el próximo arranque.
        from CODIGO_FUENTE.services.opciones import SEMILLAS
        for lista, filas in SEMILLAS.items():
            if db.execute("SELECT 1 FROM opciones WHERE lista = %s LIMIT 1", (lista,)).fetchone():
                continue
            execute_values(
                db.cursor(),
                "INSERT INTO opciones (lista, valor, extra, orden) VALUES %s ON CONFLICT (lista, valor) DO NOTHING",
                [(lista, valor, extra, orden) for orden, (valor, extra) in enumerate(filas, start=1)],
            )
        db.commit()
        print("[MIGRATION] ✅ Tabla opciones verificada")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando tabla opciones: {e}")
        db.rollback()

    # Migración: Tabla usuarios_notificaciones (destinatarios del mail de
    # stock crítico, #59) - ver #161, nunca había estado en el schema
    # versionado aunque el código que la usa ya está mergeado.
    try:
        print("[MIGRATION] Verificando tabla usuarios_notificaciones...")
        db.execute("""
            CREATE TABLE IF NOT EXISTS usuarios_notificaciones (
                id SERIAL PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                nombre TEXT,
                activo BOOLEAN NOT NULL DEFAULT TRUE,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()
        print("[MIGRATION] ✅ Tabla usuarios_notificaciones verificada")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando tabla usuarios_notificaciones: {e}")
        db.rollback()

    try:
        cols_notif = _columnas_de(db, "usuarios_notificaciones")
        if "tipo" not in cols_notif:
            db.execute("ALTER TABLE usuarios_notificaciones ADD COLUMN tipo TEXT NOT NULL DEFAULT 'STOCK_BAJO'")
            db.execute("ALTER TABLE usuarios_notificaciones DROP CONSTRAINT IF EXISTS usuarios_notificaciones_email_key")
            db.execute("""
                INSERT INTO usuarios_notificaciones (email, nombre, activo, tipo)
                SELECT email, nombre, activo, 'NUEVO_INGRESO'
                FROM usuarios_notificaciones WHERE tipo = 'STOCK_BAJO'
            """)
        db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS usuarios_notificaciones_email_tipo_key
            ON usuarios_notificaciones (email, tipo)
        """)
        db.commit()
        print("[MIGRATION] ✅ usuarios_notificaciones con tipo de aviso (#307)")
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando tipo a usuarios_notificaciones: {e}")
        db.rollback()

    # Migración: Tabla avisos_vistos (campanita de DML, #170/#258)
    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS avisos_vistos (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                tipo TEXT NOT NULL,
                ref_id INTEGER NOT NULL,
                visto_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                UNIQUE (user_id, tipo, ref_id)
            )
        """)
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando tabla avisos_vistos: {e}")
        db.rollback()

    # Migración: pedidos de repuestos de RAYPAC a DML (#341). Estados:
    # PEDIDO -> EN_PREPARACION (esta parte) -> ENVIADO -> RECIBIDO (#342);
    # CANCELADO si RAYPAC lo cancela antes de que DML lo empiece a preparar.
    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS pedidos_repuestos (
                id SERIAL PRIMARY KEY,
                estado TEXT NOT NULL DEFAULT 'PEDIDO',
                observaciones TEXT,
                creado_por INTEGER REFERENCES users(id),
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS pedidos_repuestos_detalles (
                id SERIAL PRIMARY KEY,
                pedido_id INTEGER NOT NULL REFERENCES pedidos_repuestos(id) ON DELETE CASCADE,
                codigo_repuesto TEXT NOT NULL,
                cantidad INTEGER NOT NULL CHECK (cantidad > 0)
            )
        """)
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando las tablas de pedidos de repuestos: {e}")
        db.rollback()

    # Migración: envío del pedido de DML a RAYPAC con remito y recepción (#342).
    # La recepción no suma al stock de RAYPAC (decisión de Ivo): solo deja
    # registrado qué llegó y si hubo diferencias.
    try:
        for columna in ("numero_remito TEXT UNIQUE", "fecha_envio TIMESTAMPTZ",
                        "enviado_por INTEGER REFERENCES users(id)", "fecha_recepcion TIMESTAMPTZ",
                        "recibido_por INTEGER REFERENCES users(id)"):
            db.execute(f"ALTER TABLE pedidos_repuestos ADD COLUMN IF NOT EXISTS {columna}")
        db.execute("ALTER TABLE pedidos_repuestos_detalles ADD COLUMN IF NOT EXISTS cantidad_enviada INTEGER")
        db.execute("ALTER TABLE pedidos_repuestos_detalles ADD COLUMN IF NOT EXISTS cantidad_recibida INTEGER")
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando el envío a los pedidos de repuestos: {e}")
        db.rollback()

    # Migración: Tabla dml_fichas_historial (#171) - cambios de estado de
    # cada ficha, para el historial que ve RAYPAC en dml_view.
    try:
        print("[MIGRATION] Verificando tabla dml_fichas_historial...")
        db.execute("""
            CREATE TABLE IF NOT EXISTS dml_fichas_historial (
                id SERIAL PRIMARY KEY,
                ficha_id INTEGER NOT NULL REFERENCES dml_fichas (id) ON DELETE CASCADE,
                estado TEXT NOT NULL,
                usuario_id INTEGER REFERENCES users (id),
                fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.commit()
        print("[MIGRATION] ✅ Tabla dml_fichas_historial verificada")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error creando tabla dml_fichas_historial: {e}")
        db.rollback()

    # Migración: el estado de repuesto 'COLOCADO' se eliminó (#277) - "Mover
    # a Stock" ahora guarda 'EN STOCK'. Pasa los datos viejos al mismo valor
    # para que el PDF de la ficha no muestre un estado que ya no existe.
    try:
        db.execute("UPDATE dml_repuestos SET estado_repuesto = 'EN STOCK' WHERE estado_repuesto = 'COLOCADO'")
        db.commit()
        print("[MIGRATION] ✅ Repuestos 'COLOCADO' pasados a 'EN STOCK'")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error migrando repuestos 'COLOCADO': {e}")
        db.rollback()

    # Migración (#329): el estado 'REPARACIÓN COMPLETADA' pasó a llamarse
    # 'REPARADA' (pedido del cliente). Idempotente: si ya no queda ninguno,
    # no hace nada. El nombre viejo se sigue aceptando como alias donde se lee.
    try:
        db.execute("UPDATE dml_fichas SET estado_reparacion = 'REPARADA' WHERE estado_reparacion = 'REPARACIÓN COMPLETADA'")
        db.execute("UPDATE dml_fichas_historial SET estado = 'REPARADA' WHERE estado = 'REPARACIÓN COMPLETADA'")
        db.commit()
        print("[MIGRATION] ✅ Estado 'REPARACIÓN COMPLETADA' pasado a 'REPARADA'")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error migrando el estado 'REPARACIÓN COMPLETADA': {e}")
        db.rollback()

    # Migración: Agregar campos de estado a envios_repuestos
    try:
        print("[MIGRATION] Verificando campos de estado en envios_repuestos...")
        column_names = _columnas_de(db, "envios_repuestos")

        if "estado_envio" not in column_names:
            db.execute("ALTER TABLE envios_repuestos ADD COLUMN IF NOT EXISTS estado_envio TEXT DEFAULT 'ENVIADO'")
            print("[MIGRATION] ✅ Columna estado_envio agregada")

        if "is_frozen" not in column_names:
            db.execute("ALTER TABLE envios_repuestos ADD COLUMN IF NOT EXISTS is_frozen BOOLEAN DEFAULT TRUE")
            print("[MIGRATION] ✅ Columna is_frozen agregada (TRUE=congelado por defecto)")

        if "fecha_recepcion_dml" not in column_names:
            db.execute("ALTER TABLE envios_repuestos ADD COLUMN IF NOT EXISTS fecha_recepcion_dml TIMESTAMP")
            print("[MIGRATION] ✅ Columna fecha_recepcion_dml agregada")

        if "usuario_recepcion_id" not in column_names:
            db.execute("ALTER TABLE envios_repuestos ADD COLUMN IF NOT EXISTS usuario_recepcion_id INTEGER REFERENCES users(id)")
            print("[MIGRATION] ✅ Columna usuario_recepcion_id agregada")

        db.commit()
        print("[MIGRATION] ✅ Campos de estado de envíos verificados")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando campos de estado: {e}")
        db.rollback()

    # Migración: verificación por renglón al recibir un envío (#57).
    # descripcion = la que escribe RAYPAC para un repuesto no listado (antes se
    # perdía); cantidad_recibida = lo que DML contó al recibir (NULL mientras
    # el envío no se haya recibido).
    try:
        db.execute("ALTER TABLE envios_repuestos_detalles ADD COLUMN IF NOT EXISTS descripcion TEXT")
        db.execute("ALTER TABLE envios_repuestos_detalles ADD COLUMN IF NOT EXISTS cantidad_recibida INTEGER")
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando columnas a envios_repuestos_detalles: {e}")
        db.rollback()

    # Migración: el envío de repuestos se puede guardar como borrador sin
    # remito; el remito se pide al freezar (#338). El UNIQUE se mantiene
    # (Postgres admite varios NULL).
    try:
        db.execute("ALTER TABLE envios_repuestos ALTER COLUMN numero_remito DROP NOT NULL")
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error dejando opcional el remito de envios_repuestos: {e}")
        db.rollback()

    # Migración: Agregar campos de acuse de recibo a dml_fichas
    try:
        print("[MIGRATION] Verificando campos de acuse de recibo...")
        column_names = _columnas_de(db, "dml_fichas")

        if "fecha_entrega_cliente" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS fecha_entrega_cliente TIMESTAMP")
            print("[MIGRATION] ✅ Columna fecha_entrega_cliente agregada")

        if "recibido_por" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS recibido_por TEXT")
            print("[MIGRATION] ✅ Columna recibido_por agregada")

        # #333: cuándo DML envió la ficha a RAYPAC ("Enviar a RAYPAC"). La
        # ficha recién se cierra (is_closed) con el OK de recepción de RAYPAC.
        # Las fichas ya cerradas antes del #333 se marcan como enviadas (no se
        # reabren): quedan entregadas, igual que antes.
        # #331: mano de obra (una opción de la lista MANO_DE_OBRA, #414, o NULL)
        if "mano_de_obra" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS mano_de_obra TEXT")
        if "enviada_raypac_at" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS enviada_raypac_at TIMESTAMP")
            db.execute("""
                UPDATE dml_fichas
                SET enviada_raypac_at = COALESCE(fecha_egreso::timestamp, updated_at, CURRENT_TIMESTAMP)
                WHERE is_closed = TRUE AND enviada_raypac_at IS NULL
            """)
            print("[MIGRATION] Columna enviada_raypac_at agregada")
        # #372: seguimiento del pago. Las fichas existentes (incluidas las
        # históricas) quedan en DEBE por el DEFAULT.
        if "numero_factura" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS numero_factura TEXT")
        if "pago_raypac" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS pago_raypac TEXT NOT NULL DEFAULT 'DEBE'")
        if "pago_tecnico" not in column_names:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS pago_tecnico TEXT NOT NULL DEFAULT 'DEBE'")
        # #407: el N° de ficha se asigna al enviarla a RAYPAC, así que una
        # ficha abierta puede no tenerlo. Solo cambia el constraint (no toca
        # filas); UNIQUE en Postgres admite varios NULL.
        if db.execute("""
            SELECT 1 FROM information_schema.columns
            WHERE table_name = 'dml_fichas' AND column_name = 'numero_ficha' AND is_nullable = 'NO'
        """).fetchone():
            db.execute("ALTER TABLE dml_fichas ALTER COLUMN numero_ficha DROP NOT NULL")
            print("[MIGRATION] numero_ficha ahora admite NULL (#407)")

        db.commit()
        print("[MIGRATION] ✅ Campos de acuse de recibo verificados")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando campos de acuse: {e}")
        db.rollback()

    # Migración: Rediseñar flujo Ticket → Ficha
    #
    # NOTA: el original recreaba toda la tabla `tickets` (CREATE ... AS SELECT
    # + DROP + CREATE + INSERT) porque SQLite no permite modificar un
    # constraint NOT NULL con ALTER TABLE. Postgres sí lo permite
    # directamente con ALTER COLUMN ... DROP NOT NULL, así que ese hack
    # completo (backup/drop/recreate) se elimina.
    try:
        print("[MIGRATION] Rediseñando flujo Ticket → Ficha...")

        cols_tickets = _columnas_de(db, "tickets")
        if "raypac_id" not in cols_tickets:
            db.execute("ALTER TABLE tickets ADD COLUMN IF NOT EXISTS raypac_id INTEGER REFERENCES raypac_entries(id)")
            print("[MIGRATION] ✅ Columna raypac_id agregada a tickets")

        cols_fichas = _columnas_de(db, "dml_fichas")
        if "ticket_id" not in cols_fichas:
            db.execute("ALTER TABLE dml_fichas ADD COLUMN IF NOT EXISTS ticket_id INTEGER REFERENCES tickets(id)")
            print("[MIGRATION] ✅ Columna ticket_id agregada a dml_fichas")

        cols_tickets = _columnas_de(db, "tickets")

        campos_texto = ["fecha_ingreso", "tecnico_responsable", "observaciones"]
        for campo in campos_texto:
            if campo not in cols_tickets:
                db.execute(f"ALTER TABLE tickets ADD COLUMN IF NOT EXISTS {campo} TEXT")
                print(f"[MIGRATION] ✅ Columna {campo} agregada a tickets")

        # Componentes del estado del equipo: una columna por parte (#409: la
        # lista sale de PARTES_EQUIPO en config.py). Las 12 de siempre ya
        # existen con DEFAULT 'BUENO'; las nuevas van sin default (NULL = un
        # ticket de antes, que no las inspeccionó).
        from CODIGO_FUENTE.config import PARTES_EQUIPO
        for _nombre, componente in PARTES_EQUIPO:
            if componente not in cols_tickets:
                db.execute(f"ALTER TABLE tickets ADD COLUMN IF NOT EXISTS {componente} TEXT")
                print(f"[MIGRATION] ✅ Columna {componente} agregada a tickets")

        # Postgres permite modificar el constraint NOT NULL directamente,
        # sin recrear la tabla como había que hacer en SQLite.
        db.execute("ALTER TABLE tickets ALTER COLUMN ficha_id DROP NOT NULL")
        print("[MIGRATION] ✅ ficha_id en tickets ahora es NULLABLE")

        db.commit()
        print("[MIGRATION] ✅ Flujo Ticket → Ficha configurado")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error en migración de flujo: {e}")
        db.rollback()

    # Migración #409: las fichas que siguen en reparación (no enviadas a
    # RAYPAC) pasan a la lista nueva de partes: se renombran las 4 que
    # cambiaron de nombre y se agregan las que faltan, sin revisar. Las
    # cerradas o ya enviadas quedan como se inspeccionaron. Son dos consultas
    # para todas las fichas juntas (en Render cada consulta tarda, ver #390),
    # y se pueden repetir sin duplicar nada.
    try:
        from CODIGO_FUENTE.services.partes import actualizar_fichas_abiertas
        actualizar_fichas_abiertas(db)
        db.commit()
        print("[MIGRATION] ✅ Fichas en reparación con la lista nueva de partes (#409)")
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error pasando las fichas abiertas a las partes nuevas: {e}")
        db.rollback()

    # Migración #430: cada parte guarda también su "Estado de ticket" (cómo
    # llegó la máquina), aparte del estado actual que edita el técnico. Las
    # fichas que ya existían lo toman de su ticket; va después de la del #409
    # para que las partes que esa agrega también lo tengan.
    try:
        from CODIGO_FUENTE.services.partes import completar_estado_ticket
        db.execute("ALTER TABLE dml_partes ADD COLUMN IF NOT EXISTS estado_ticket TEXT")
        completar_estado_ticket(db)
        db.commit()
        print("[MIGRATION] ✅ Partes con estado de ticket (#430)")
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error completando el estado de ticket de las partes: {e}")
        db.rollback()

    # Migración #431: cada repuesto guarda a qué parte de la ficha va. Los que
    # ya estaban cargados quedan sin parte (NULL) y no aparecen en la tabla.
    try:
        db.execute("ALTER TABLE dml_repuestos ADD COLUMN IF NOT EXISTS parte TEXT")
        db.commit()
    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando la parte de los repuestos: {e}")
        db.rollback()

    # Migración: Agregar tipo_entrega a envios_repuestos
    try:
        print("[MIGRATION] Verificando campo tipo_entrega en envios_repuestos...")
        column_names = _columnas_de(db, "envios_repuestos")

        if "tipo_entrega" not in column_names:
            db.execute("ALTER TABLE envios_repuestos ADD COLUMN IF NOT EXISTS tipo_entrega TEXT DEFAULT 'REPUESTOS'")
            print("[MIGRATION] ✅ Columna tipo_entrega agregada a envios_repuestos")

        db.commit()
        print("[MIGRATION] ✅ Campo tipo_entrega verificado")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando tipo_entrega: {e}")
        db.rollback()

    # Migración: Agregar estado_envio_equipos a raypac_entries
    try:
        print("[MIGRATION] Verificando campo estado_envio_equipos en raypac_entries...")
        raypac_col_names = _columnas_de(db, "raypac_entries")

        if "estado_envio_equipos" not in raypac_col_names:
            db.execute("ALTER TABLE raypac_entries ADD COLUMN IF NOT EXISTS estado_envio_equipos TEXT DEFAULT 'PENDIENTE'")
            print("[MIGRATION] ✅ Columna estado_envio_equipos agregada a raypac_entries")

        if "fecha_envio_equipos" not in raypac_col_names:
            db.execute("ALTER TABLE raypac_entries ADD COLUMN IF NOT EXISTS fecha_envio_equipos TIMESTAMP")
            print("[MIGRATION] ✅ Columna fecha_envio_equipos agregada a raypac_entries")

        db.commit()
        print("[MIGRATION] ✅ Campos de estado de envío de equipos verificados")

    except Exception as e:
        fallas.append(str(e))
        print(f"[MIGRATION] ⚠️  Error agregando campos de envío de equipos: {e}")
        db.rollback()

    # TODO SEGURIDAD (Épica 2): acá el app.py original tiene un bloque
    # "Migración de hashes de contraseñas" que re-escribe el password_hash de
    # 4 usuarios con valores hardcodeados en el código (dict CORRECT_HASHES),
    # cada vez que arranca la app. Es el mismo bug que las tareas pendientes
    # "credenciales hardcodeadas" + "passwords que se revierten en cada
    # arranque" de la Épica 2 - son el mismo bloque de código.
    # Lo dejamos fuera de este refactor a propósito: cuando ataquemos esa
    # épica, hay que reemplazarlo por un mecanismo real (reset manual desde
    # admin, o seed solo si el usuario no existe todavía) en vez de
    # sobreescribir el hash en cada arranque del server.

    return fallas


def _huella_migraciones():
    """Huella de los archivos que definen migraciones y datos iniciales:
    cambia sola cuando alguien toca migrate_db() o el seed (o la
    normalización de ubicaciones físicas que usa una migración, #309, o las
    semillas de Admin → Listas, #400)."""
    h = hashlib.sha256()
    base = os.path.dirname(os.path.abspath(__file__))
    for archivo in ("extensions.py", os.path.join("services", "seed.py"),
                    os.path.join("services", "ubicacion_fisica.py"),
                    os.path.join("services", "opciones.py"),
                    os.path.join("services", "partes.py"),  # #409: fichas abiertas -> partes nuevas
                    "config.py"):  # #409: PARTES_EQUIPO define columnas de tickets
        with open(os.path.join(base, archivo), "rb") as f:
            h.update(f.read().replace(bytes([13, 10]), bytes([10])))  # CRLF -> LF
    return h.hexdigest()


def preparar_base():
    """Migraciones + datos iniciales, solo si cambiaron desde la última vez.

    #244: antes se corrían completas en el primer request de cada arranque
    (~63 consultas; en Render, con la base en São Paulo, más de 10 s para el
    primero que entraba). Como son idempotentes, alcanza con correrlas
    cuando cambia el código que las define: se guarda la huella de esos
    archivos en app_meta y si coincide se saltean.
    """
    from CODIGO_FUENTE.services.seed import load_seed_data

    db = get_db()
    db.execute("CREATE TABLE IF NOT EXISTS app_meta (clave TEXT PRIMARY KEY, valor TEXT)")
    db.commit()
    huella = _huella_migraciones()
    guardada = db.execute("SELECT valor FROM app_meta WHERE clave = 'migraciones'").fetchone()
    if guardada and guardada["valor"] == huella:
        print("[MIGRATIONS] Sin cambios desde el último arranque, se saltean", file=sys.stderr, flush=True)
        return False

    fallas = migrate_db()
    load_seed_data(db)
    db.commit()
    if fallas:
        # Si alguna migración falló no se guarda la huella: así se vuelven a
        # intentar en el próximo arranque. Antes se guardaba igual y la que
        # había fallado no se reintentaba nunca más (en prod faltó la tabla
        # opciones y "Nuevo ingreso" de RAYPAC daba Internal Server Error).
        print(f"[MIGRATIONS] {len(fallas)} migración(es) fallaron; se reintentan en el próximo arranque",
              file=sys.stderr, flush=True)
        return False
    db.execute(
        """INSERT INTO app_meta (clave, valor) VALUES ('migraciones', %s)
           ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor""",
        (huella,),
    )
    db.commit()
    return True


def init_db():
    db = get_db()
    migrate_db()  # Aplicar migraciones

    # Cargar datos iniciales (asumimos BD nueva)
    try:
        print("[SEED] 🌱 Cargando datos iniciales...", file=sys.stderr, flush=True)
        from CODIGO_FUENTE.services.seed import (
            load_seed_data,  # se crea en el siguiente checkpoint
        )
        db = get_db()
        load_seed_data(db)
        db.commit()
        print("[SEED] ✅ Datos iniciales cargados exitosamente", file=sys.stderr, flush=True)
    except Exception as e:
        import traceback
        print(f"[SEED] ❌ Error cargando datos: {e}", file=sys.stderr, flush=True)
        traceback.print_exc(file=sys.stderr)
