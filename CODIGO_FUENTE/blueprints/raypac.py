import re
import sys
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from markupsafe import escape

from CODIGO_FUENTE.decorators import (
    get_current_user,
    log_action,
    log_actions,
    login_required,
    permission_required,
    role_required,
)
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services.avisos import marcar_visto, reiniciar_vistos
from CODIGO_FUENTE.services.flujo import build_flow_steps
from CODIGO_FUENTE.services.mail import get_destinatarios, send_mail
from CODIGO_FUENTE.services.opciones import COMERCIAL, MODELO_MAQUINA, TIPO_MAQUINA, opcion_activa
from CODIGO_FUENTE.services.remito import normalizar_remito, numero_para_input

raypac_bp = Blueprint("raypac", __name__, url_prefix="/raypac")

# #340: modelo para lo que no es una máquina (cargador, batería suelta...)
MODELO_OTRA = "OTRA"
MODELO_OTRA_MAX = 60
TIPO_OTRA = "OTRO"


CODIGO_DESFREEZE_AYUDA = "los últimos 4 dígitos del remito"


def _comercial_y_mail(comercial, entry=None):
    """(comercial, mail) a guardar, o (None, None) si no es válido.

    #400: el comercial tiene que estar activo en Admin → Listas, y el mail
    sale de ahí (no del formulario, que es de solo lectura pero se puede
    tocar). Al editar, se acepta dejar el comercial que el ingreso ya tenía
    aunque se haya dado de baja, con su mail de siempre.
    """
    opcion = opcion_activa(COMERCIAL, comercial)
    if opcion:
        return opcion["valor"], opcion["extra"]
    if entry and comercial and comercial == entry["comercial"]:
        return entry["comercial"], entry["mail_comercial"]
    return None, None


def codigos_desfreeze(numero_remito):
    """Códigos que acepta "Desfreezar Definitivamente" para un remito.

    #305: el código son los últimos 4 dígitos del remito (así lo describe el
    cliente). Sirve igual para los ingresos freezados en la época del #292,
    cuyo "remito" era el N° de serie: sus últimos 4 caracteres. Por
    compatibilidad, los remitos 00001-XXXXXXXX aceptan también los 8 dígitos
    después del guión, que era el código antes del #292.
    """
    remito = (numero_remito or "").strip().upper()
    if not remito:
        return set()
    codigos = {remito[-4:]}
    if re.match(r'^\d{4,5}-\d{8}$', remito):
        codigos.add(remito.split('-')[-1])
    return codigos


def _obtener_clientes(db):
    """Lista de clientes para el desplegable con autoaprendizaje (RF03)."""
    rows = db.execute("SELECT nombre FROM clientes ORDER BY nombre").fetchall()
    return [r["nombre"] for r in rows]


def _registrar_cliente_si_corresponde(db, cliente, guardar_nuevo):
    """Si el usuario escribió un cliente que no estaba en la lista y confirmó
    guardarlo (checkbox/confirm del form), lo agrega al catálogo para que
    aparezca sugerido en los próximos ingresos."""
    if not guardar_nuevo or not cliente:
        return
    existe = db.execute("SELECT id FROM clientes WHERE LOWER(nombre) = LOWER(%s)", (cliente,)).fetchone()
    if not existe:
        db.execute("INSERT INTO clientes (nombre) VALUES (%s) ON CONFLICT (nombre) DO NOTHING", (cliente,))


@raypac_bp.route("")
@login_required
@permission_required(read_roles=["DML_ST"], write_roles=["RAYPAC"])
def raypac_list(readonly=False):
    user = get_current_user()
    db = get_db()

    buscar = request.args.get("buscar", "")
    estado = request.args.get("estado", "")

    # Mismo patrón de búsqueda/filtro que tickets_list (#193). "Estado" acá
    # filtra por freeze (lo que ya muestra la columna "Estado" de la tabla),
    # no por el estado de la ficha DML asociada - ese es un dato de otra
    # tabla y ya tiene su propio filtro en /dml.
    query = """
            SELECT r.*,
                   (SELECT COUNT(*) FROM dml_fichas f WHERE f.raypac_id = r.id) AS fichas_count,
                   (SELECT f.id FROM dml_fichas f WHERE f.raypac_id = r.id ORDER BY f.created_at DESC LIMIT 1) AS ficha_id,
                   (SELECT f.numero_ficha FROM dml_fichas f WHERE f.raypac_id = r.id ORDER BY f.created_at DESC LIMIT 1) AS numero_ficha,
                   (SELECT f.estado_reparacion FROM dml_fichas f WHERE f.raypac_id = r.id ORDER BY f.created_at DESC LIMIT 1) AS estado_ficha,
                   (SELECT t.id FROM tickets t WHERE t.raypac_id = r.id ORDER BY t.created_at DESC LIMIT 1) AS ticket_id,
                   (SELECT t.numero_ticket FROM tickets t WHERE t.raypac_id = r.id ORDER BY t.created_at DESC LIMIT 1) AS ticket_numero
            FROM raypac_entries r
            WHERE 1=1
    """
    params = []

    if buscar:
        query += """ AND (r.cliente ILIKE %s
                       OR r.numero_serie ILIKE %s
                       OR r.modelo_maquina ILIKE %s
                       OR r.comercial ILIKE %s
                       OR r.numero_remito ILIKE %s)"""
        comodin = f"%{buscar}%"
        params.extend([comodin, comodin, comodin, comodin, comodin])

    if estado == "FREEZADO":
        query += " AND r.is_frozen = TRUE"
    elif estado == "EDITABLE":
        query += " AND r.is_frozen = FALSE"

    query += " ORDER BY r.created_at DESC"

    try:
        entries = db.execute(query, params).fetchall()
    except Exception as e:
        db.rollback()  # En caso de error, revertir la transacción
        # Si hay error en la query, mostrar mensaje y retornar lista vacía
        flash(f"Error al cargar ingresos RAYPAC: {e!s}", "error")
        entries = []

    # Configuración de badges para estados de fichas DML.
    # Claves = valores reales de dml_fichas.estado_reparacion (ver dml_edit.html
    # y dml.py estados_orden). Colores acordados con David - ver issue #44.
    estado_config = {
        "A LA ESPERA DE REVISIÓN": {"color": "#ffffff", "texto_color": "#000000", "texto": "A la Espera de Revisión"},
        "REVISION_INICIAL": {"color": "#ffffff", "texto_color": "#000000", "texto": "A la Espera de Revisión"},  # alias legado, ver #44
        "EN REPARACIÓN": {"color": "#0dcaf0", "texto_color": "#000000", "texto": "En Reparación"},
        "EN REPARACION": {"color": "#0dcaf0", "texto_color": "#000000", "texto": "En Reparación"},  # alias sin tilde, ver #44
        "A LA ESPERA DE REPUESTOS": {"color": "#fd7e14", "texto_color": "#000000", "texto": "A la Espera de Repuestos"},
        "A LA ESPERA DE APROBACIÓN DE PRESUPUESTO": {"color": "#fd7e14", "texto_color": "#000000", "texto": "A la Espera de Aprobación de Presupuesto"},  # #260
        "REPARADA": {"color": "#0dcaf0", "texto_color": "#000000", "texto": "Reparada"},  # #329
        "REPARACIÓN COMPLETADA": {"color": "#0dcaf0", "texto_color": "#000000", "texto": "Reparada"},  # alias legado, ver #329
        "MÁQUINA LISTA PARA RETIRAR": {"color": "#ffc107", "texto_color": "#000000", "texto": "Lista para Retirar"},
        "MÁQUINA ENTREGADA": {"color": "#28a745", "texto_color": "#ffffff", "texto": "Máquina Entregada"}
    }

    return render_template("raypac_list.html", entries=entries, user_role=user['role'], readonly=readonly,
                            estado_config=estado_config, buscar=buscar, estado=estado)


@raypac_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def raypac_new():
    user = get_current_user()
    db = get_db()

    if request.method == "POST":
        try:
            fecha = request.form.get("fecha_recepcion") or datetime.now().strftime("%Y-%m-%d")
            tipo_solicitud = request.form.get("tipo_solicitud")
            cliente = request.form.get("cliente")
            numero_serie = request.form.get("numero_serie")
            modelo = request.form.get("modelo_maquina")
            tipo_maquina = request.form.get("tipo_maquina")
            numero_bateria = request.form.get("numero_bateria") or "NO APLICA"
            numero_cargador = request.form.get("numero_cargador") or "NO APLICA"
            diagnostico = request.form.get("diagnostico_ingreso")
            comercial, mail_comercial = _comercial_y_mail(request.form.get("comercial"))
            contacto_cliente = request.form.get("contacto_cliente")
            email_cliente = request.form.get("email_cliente")
            guardar_cliente_nuevo = request.form.get("guardar_cliente_nuevo") == "1"

            # #340: "OTRA" es algo que no es una máquina (un cargador, una batería
            # suelta). Se guarda como modelo "OTRA: <lo que se envía>" para que
            # salga igual en ticket, ficha, PDF y listados, y el tipo queda OTRO.
            if modelo == MODELO_OTRA:
                que_se_envia = " ".join((request.form.get("modelo_otra") or "").split()).upper()
                if not que_se_envia:
                    flash("Elegiste OTRA en el modelo: escribí qué se envía (ej. CARGADOR, BATERÍA).", "error")
                    return render_template("raypac_form.html", clientes=_obtener_clientes(db))
                if len(que_se_envia) > MODELO_OTRA_MAX:
                    flash(f"Qué se envía no puede tener más de {MODELO_OTRA_MAX} caracteres.", "error")
                    return render_template("raypac_form.html", clientes=_obtener_clientes(db))
                modelo = f"{MODELO_OTRA}: {que_se_envia}"
                tipo_maquina = TIPO_OTRA
            # #413: el modelo y el tipo tienen que estar activos en Admin → Listas
            # (antes se guardaba cualquier texto que llegara en el formulario)
            elif modelo and not opcion_activa(MODELO_MAQUINA, modelo):
                flash("Elegí un modelo de máquina de la lista.", "error")
                return render_template("raypac_form.html", clientes=_obtener_clientes(db))
            elif tipo_maquina and not opcion_activa(TIPO_MAQUINA, tipo_maquina):
                flash("Elegí un tipo de máquina de la lista.", "error")
                return render_template("raypac_form.html", clientes=_obtener_clientes(db))

            # Validación básica
            if not all([tipo_solicitud, cliente, numero_serie, modelo, tipo_maquina, comercial, mail_comercial]):
                flash("Por favor completa todos los campos obligatorios.", "error")
                return render_template("raypac_form.html", clientes=_obtener_clientes(db))

            # #259: la misma máquina puede entrar varias veces, así que no se
            # bloquea un N° de serie repetido - solo se avisa, por si fue una
            # carga duplicada sin querer.
            ingresos_previos = db.execute(
                "SELECT COUNT(*) AS n FROM raypac_entries WHERE numero_serie = %s", (numero_serie,)
            ).fetchone()['n']

            # Número correlativo interno
            correlativo = db.execute("SELECT COALESCE(MAX(numero_correlativo), 0) + 1 AS next FROM raypac_entries").fetchone()['next']

            # NOTA: SQLite no devuelve el id insertado en el mismo INSERT (por
            # eso el código original hacía un segundo SELECT con
            # last_insert_rowid(), que no existe en Postgres). Postgres sí
            # permite pedirlo directo con RETURNING id, en una sola query.
            row = db.execute("""
                INSERT INTO raypac_entries
                (numero_correlativo, fecha_recepcion, tipo_solicitud, cliente, numero_serie, modelo_maquina, tipo_maquina,
                 numero_bateria, numero_cargador, diagnostico_ingreso, comercial, mail_comercial, contacto_cliente, email_cliente)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (correlativo, fecha, tipo_solicitud, cliente, numero_serie, modelo, tipo_maquina,
                  numero_bateria, numero_cargador, diagnostico, comercial, mail_comercial, contacto_cliente, email_cliente)).fetchone()

            _registrar_cliente_si_corresponde(db, cliente, guardar_cliente_nuevo)
            db.commit()

            raypac_id = row['id']
            log_action(user['id'], "CREATE", "raypac_entries", raypac_id, None,
                      f"Ingreso RAYPAC: {cliente} - {numero_serie}")

            flash("Ingreso RAYPAC registrado correctamente.", "success")
            if ingresos_previos:
                veces = "1 vez" if ingresos_previos == 1 else f"{ingresos_previos} veces"
                flash(f"ℹ️ Esta máquina (N° de serie {numero_serie}) ya ingresó {veces} antes.", "info")
            return redirect(url_for("raypac.raypac_view", id=raypac_id))
        except Exception as e:
            db.rollback()  # Revertir la transacción en caso de error
            flash(f"Error al guardar: {e!s}", "error")
            return render_template("raypac_form.html", clientes=_obtener_clientes(db))

    return render_template("raypac_form.html", clientes=_obtener_clientes(db))


@raypac_bp.route("/<int:id>")
@login_required
@permission_required(read_roles=["DML_ST"], write_roles=["RAYPAC"])
def raypac_view(id, readonly=False):
    user = get_current_user()
    db = get_db()
    entry = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (id,)).fetchone()

    if not entry:
        flash("Registro no encontrado.", "error")
        return redirect(url_for("raypac.raypac_list"))

    # Campanita de DML (#258): abrir el detalle saca la máquina de "sin ver"
    marcar_visto(user, "MAQUINA", id)

    # Verificar si existe un ticket asociado
    ticket = db.execute("SELECT numero_ticket FROM tickets WHERE raypac_id = %s", (id,)).fetchone()

    # Verificar si ya existe una ficha DML - sin esto, la tarjeta "Crear Ficha
    # DML" seguía ofreciendo crear una nueva para siempre (ticket ya existe,
    # así que "ticket" arriba sigue siendo verdadero) aunque la ficha ya
    # estuviera creada e incluso cerrada. dml_new() rechaza el intento con un
    # mensaje confuso ("Debe crear un ticket primero") porque busca un ticket
    # sin ficha_id asociado, que deja de existir en cuanto la ficha se crea.
    ficha = db.execute(
        "SELECT id FROM dml_fichas WHERE raypac_id = %s ORDER BY created_at DESC LIMIT 1",
        (id,)
    ).fetchone()

    # #158: tracker de 3 pasos (Ingreso/Envío/Recibido) - es el tramo que
    # le compete a RAYPAC, se corta ahí (crear ticket/ficha ya es del lado
    # DML, ver dml_view()/ticket_view()).
    if entry['estado_envio_equipos'] == 'RECIBIDO':
        current_step = 3
    elif entry['is_frozen']:
        current_step = 2
    else:
        current_step = 1
    flow_steps = build_flow_steps(["Ingreso RAYPAC", "Envío a DML", "Recibido en DML"], current_step)

    return render_template("raypac_view.html", entry=entry, user_role=user['role'], readonly=readonly,
                            ticket=ticket, ficha=ficha, flow_steps=flow_steps,
                            codigo_desfreeze_ayuda=CODIGO_DESFREEZE_AYUDA,
                            remito_precargado=numero_para_input(entry['numero_remito']))


@raypac_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def raypac_edit(id):
    user = get_current_user()
    db = get_db()
    entry = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (id,)).fetchone()

    if not entry:
        flash("Registro no encontrado.", "error")
        return redirect(url_for("raypac.raypac_list"))

    # #133: un registro freezado es inmutable por esta vía. El único camino
    # real para volver a editar es desfrezarlo antes con raypac_unfreeze()
    # (últimos 4 dígitos del remito, botón "Desfreezar Definitivamente"). El
    # mecanismo viejo de aceptar un unfreeze_code acá adentro era código
    # muerto: ningún template lo alcanzaba (raypac_view.html ya oculta el
    # botón "Editar" para todos los roles mientras is_frozen sea true).
    if entry['is_frozen']:
        flash("Este registro está freezado. Desfreezalo antes de editar.", "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    if request.method == "POST":
        try:
            fecha = request.form.get("fecha_recepcion")
            tipo_solicitud = request.form.get("tipo_solicitud")
            cliente = request.form.get("cliente")
            numero_serie = request.form.get("numero_serie")
            diagnostico = request.form.get("diagnostico_ingreso")
            comercial, mail_comercial = _comercial_y_mail(request.form.get("comercial"), entry)
            contacto_cliente = request.form.get("contacto_cliente")
            email_cliente = request.form.get("email_cliente")
            guardar_cliente_nuevo = request.form.get("guardar_cliente_nuevo") == "1"

            if not comercial:
                flash("Elegí un comercial de la lista.", "error")
                return render_template("raypac_form.html", entry=entry, edit=True, clientes=_obtener_clientes(db))

            db.execute("""
                UPDATE raypac_entries
                SET fecha_recepcion=%s, tipo_solicitud=%s, cliente=%s, numero_serie=%s,
                    diagnostico_ingreso=%s, comercial=%s, mail_comercial=%s, contacto_cliente=%s, email_cliente=%s, updated_at=CURRENT_TIMESTAMP
                WHERE id = %s
            """, (fecha, tipo_solicitud, cliente, numero_serie, diagnostico, comercial, mail_comercial, contacto_cliente, email_cliente, id))

            _registrar_cliente_si_corresponde(db, cliente, guardar_cliente_nuevo)
            db.commit()

            log_action(user['id'], "UPDATE", "raypac_entries", id, None,
                      f"Actualización: {cliente}")

            flash("Ingreso RAYPAC actualizado.", "success")
            return redirect(url_for("raypac.raypac_view", id=id))
        except Exception as e:
            db.rollback()
            flash(f"Error: {e!s}", "error")

    return render_template("raypac_form.html", entry=entry, edit=True, clientes=_obtener_clientes(db))


@raypac_bp.route("/<int:id>/freeze", methods=["POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def raypac_freeze(id):
    user = get_current_user()
    db = get_db()
    entry = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (id,)).fetchone()

    if not entry:
        flash("Registro no encontrado.", "error")
        return redirect(url_for("raypac.raypac_list"))

    if entry['is_frozen']:
        flash("El registro ya está freezado.", "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    # #305: el remito lo carga RAYPAC a mano (el #292 había puesto el N° de
    # serie, fue un malentendido del #259). Obligatorio: "toda máquina viene
    # con remito" (David, 2026-11-15). Se puede repetir: varias máquinas
    # viajan con el mismo remito, así que no se valida que sea único.
    numero_remito, error = normalizar_remito(request.form.get("numero_remito"))
    if error:
        flash(error, "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    db.execute("""
    UPDATE raypac_entries
    SET is_frozen = TRUE, frozen_at = CURRENT_TIMESTAMP, numero_remito = %s,
        estado_envio_equipos = CASE
            WHEN estado_envio_equipos = 'RECIBIDO' THEN estado_envio_equipos
            ELSE 'ENVIADO'
        END,
        fecha_envio_equipos = CASE
            WHEN estado_envio_equipos = 'RECIBIDO' THEN fecha_envio_equipos
            ELSE CURRENT_TIMESTAMP
        END
    WHERE id = %s
""", (numero_remito, id))
    # Si se había desfreezado y vuelve a salir, es un envío nuevo para la
    # campanita de DML (#258): se le vuelve a mostrar a todos.
    reiniciar_vistos("MAQUINA", id)
    db.commit()

    log_action(user['id'], "FREEZE", "raypac_entries", id, None,
              f"Freezado con remito {numero_remito} - Equipo enviado a DML")

    mensaje = f"Máquina freezada y enviada a ST con el remito {numero_remito}."
    if _avisar_nuevo_ingreso([{**dict(entry), "numero_remito": numero_remito}]) is False:
        flash(f"{mensaje} No se pudo mandar el aviso por mail a DML (revisar logs).", "warning")
    else:
        flash(mensaje, "success")
    return redirect(url_for("raypac.raypac_view", id=id))


@raypac_bp.route("/freeze-varias", methods=["POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def raypac_freeze_varias():
    """#432: freezar y enviar a DML varias máquinas juntas, con el mismo
    remito. El remito es lo que agrupa el envío (no hay una entidad
    "paquete"). Todo o nada: si alguna ya no existe o ya está freezada, no
    se envía ninguna. Sale un solo mail a DML con todas."""
    user = get_current_user()
    db = get_db()
    volver = redirect(url_for("raypac.raypac_list"))

    try:
        ids = sorted({int(i) for i in request.form.getlist("ids")})
    except ValueError:
        ids = []
    if not ids:
        flash("Tildá al menos una máquina para enviar.", "error")
        return volver

    numero_remito, error = normalizar_remito(request.form.get("numero_remito"))
    if error:
        flash(error, "error")
        return volver

    try:
        # FOR UPDATE: si otro usuario freeza alguna al mismo tiempo, espera
        # y la ve ya freezada, en vez de freezarla dos veces.
        entries = db.execute(
            "SELECT * FROM raypac_entries WHERE id = ANY(%s) ORDER BY id FOR UPDATE",
            (ids,),
        ).fetchall()
        if len(entries) != len(ids):
            db.rollback()
            flash("Alguna de las máquinas tildadas ya no existe. No se envió ninguna.", "error")
            return volver
        ya_freezadas = [e for e in entries if e['is_frozen']]
        if ya_freezadas:
            db.rollback()
            series = ", ".join(e['numero_serie'] or f"#{e['id']}" for e in ya_freezadas)
            flash(f"Ya estaban freezadas: {series}. No se envió ninguna; refrescá la lista y volvé a elegir.",
                  "error")
            return volver

        # Mismo UPDATE que raypac_freeze(), para todas juntas
        db.execute("""
        UPDATE raypac_entries
        SET is_frozen = TRUE, frozen_at = CURRENT_TIMESTAMP, numero_remito = %s,
            estado_envio_equipos = CASE
                WHEN estado_envio_equipos = 'RECIBIDO' THEN estado_envio_equipos
                ELSE 'ENVIADO'
            END,
            fecha_envio_equipos = CASE
                WHEN estado_envio_equipos = 'RECIBIDO' THEN fecha_envio_equipos
                ELSE CURRENT_TIMESTAMP
            END
        WHERE id = ANY(%s)
        """, (numero_remito, ids))
        for id_ in ids:
            reiniciar_vistos("MAQUINA", id_)  # campanita de DML (#258)
        # Un registro por máquina en el historial, como el freezado de a una.
        # log_actions hace el commit: freezado e historial entran juntos.
        log_actions(user['id'], "FREEZE", "raypac_entries", [
            (id_, None, f"Freezado con remito {numero_remito} - Equipo enviado a DML (envío de {len(ids)})")
            for id_ in ids
        ])
    except Exception as e:
        db.rollback()
        flash(f"No se pudo enviar: {e!s}. No se envió ninguna.", "error")
        return volver

    s_ = "s" if len(ids) > 1 else ""
    mensaje = f"{len(ids)} máquina{s_} freezada{s_} y enviada{s_} a ST con el remito {numero_remito}."
    enviadas = [{**dict(e), "numero_remito": numero_remito} for e in entries]
    if _avisar_nuevo_ingreso(enviadas) is False:
        flash(f"{mensaje} No se pudo mandar el aviso por mail a DML (revisar logs).", "warning")
    else:
        flash(mensaje, "success")
    return volver


def _avisar_nuevo_ingreso(entries):
    """#324: mail a DML (destinatarios "Nuevo pedido o máquina ingresada")
    cuando RAYPAC freeza y envía máquinas. Respuesta 3.1 de David.
    #432: entries es la lista de máquinas del envío; si van varias juntas
    (mismo remito) sale un solo mail con todas.

    Devuelve None si no hay destinatarios configurados, True si salieron
    todos y False si alguno falló. Nunca rompe el freezado: ya está
    commiteado cuando se llama."""
    try:
        destinatarios = get_destinatarios("NUEVO_INGRESO")
        if not destinatarios:
            return None

        def campo(entry, nombre):
            return escape(entry.get(nombre) or "-")

        def link(entry):
            return url_for("raypac.raypac_view", id=entry["id"], _external=True)

        if len(entries) == 1:
            entry = entries[0]
            diagnostico = escape(entry.get("diagnostico_ingreso") or "Sin diagnóstico cargado")
            html = f"""
            <h3>🚚 Nueva máquina enviada por RAYPAC</h3>
            <p><strong>Cliente:</strong> {campo(entry, "cliente")}</p>
            <p><strong>N° de serie:</strong> {campo(entry, "numero_serie")}</p>
            <p><strong>Modelo:</strong> {campo(entry, "modelo_maquina")}</p>
            <p><strong>Tipo de solicitud:</strong> {campo(entry, "tipo_solicitud")}</p>
            <p><strong>Remito:</strong> {campo(entry, "numero_remito")}</p>
            <p><strong>Diagnóstico de ingreso:</strong><br>{diagnostico}</p>
            <p><a href="{link(entry)}">Ver el ingreso en el sistema</a></p>
            """
            asunto = f"🚚 Nueva máquina de RAYPAC: {entry.get('cliente') or ''} - serie {entry.get('numero_serie') or ''}"
        else:
            celda = 'style="border: 1px solid #ccc; padding: 4px 8px;"'
            filas = "".join(
                f"<tr><td {celda}>{campo(e, 'cliente')}</td><td {celda}>{campo(e, 'numero_serie')}</td>"
                f"<td {celda}>{campo(e, 'modelo_maquina')}</td><td {celda}>{campo(e, 'tipo_solicitud')}</td>"
                f'<td {celda}><a href="{link(e)}">Ver</a></td></tr>'
                for e in entries
            )
            remito = campo(entries[0], "numero_remito")
            html = f"""
            <h3>🚚 {len(entries)} máquinas enviadas juntas por RAYPAC</h3>
            <p><strong>Remito:</strong> {remito}</p>
            <table style="border-collapse: collapse;">
                <tr><th {celda}>Cliente</th><th {celda}>N° de serie</th><th {celda}>Modelo</th>
                    <th {celda}>Tipo de solicitud</th><th {celda}></th></tr>
                {filas}
            </table>
            """
            asunto = f"🚚 {len(entries)} máquinas de RAYPAC - remito {entries[0].get('numero_remito') or ''}"
        resultados = [send_mail(email, asunto, html) for email in destinatarios]
        return all(resultados)
    except Exception as e:
        print(f"Error enviando aviso de nuevo ingreso RAYPAC: {e}", file=sys.stderr, flush=True)
        return False


@raypac_bp.route("/<int:id>/unfreeze", methods=["POST"])
@login_required
@role_required("ADMIN")  # RESTRICCIÓN: Solo ADMIN puede desfreezar
def raypac_unfreeze(id):
    """Descongelar un ingreso RAYPAC con código (solo ADMIN)"""
    user = get_current_user()
    db = get_db()
    entry = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (id,)).fetchone()

    if not entry:
        flash("Registro no encontrado.", "error")
        return redirect(url_for("raypac.raypac_list"))

    if not entry['is_frozen']:
        flash("El registro no está freezado.", "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    unfreeze_code = request.form.get("unfreeze_code", "").strip()

    if unfreeze_code.upper() not in codigos_desfreeze(entry['numero_remito']):
        flash(f"⚠️ Código incorrecto. Use {CODIGO_DESFREEZE_AYUDA} ({entry['numero_remito']}).", "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    # Al desfreezar, el envío a DML queda sin confirmar de nuevo (vuelve a
    # PENDIENTE) — salvo que DML ya haya recepcionado el equipo, en cuyo caso
    # no se pisa esa confirmación solo porque se reabrió el registro para editar.
    db.execute("""
        UPDATE raypac_entries
        SET is_frozen = FALSE, frozen_at = NULL,
            estado_envio_equipos = CASE
                WHEN estado_envio_equipos = 'RECIBIDO' THEN estado_envio_equipos
                ELSE 'PENDIENTE'
            END
        WHERE id = %s
    """, (id,))
    db.commit()

    log_action(user['id'], "UNFREEZE", "raypac_entries", id, None, "Descongelado")

    flash("✅ Máquina descongelada correctamente.", "success")
    return redirect(url_for("raypac.raypac_view", id=id))


@raypac_bp.route("/<int:id>/recepcionar", methods=["POST"])
@login_required
@role_required("ADMIN", "DML_ST")
def raypac_recepcionar_dml(id):
    """DML recepciona el equipo y actualiza estado a RECIBIDO"""
    user = get_current_user()
    db = get_db()
    entry = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (id,)).fetchone()

    if not entry:
        flash("Registro no encontrado.", "error")
        return redirect(url_for("raypac.raypac_list"))

    if not entry['is_frozen']:
        flash("El equipo debe estar enviado (freezado) para poder recepcionarlo.", "error")
        return redirect(url_for("raypac.raypac_view", id=id))

    if entry['estado_envio_equipos'] == 'RECIBIDO':
        flash("Este equipo ya fue recepcionado en DML.", "warning")
        return redirect(url_for("raypac.raypac_view", id=id))

    db.execute("""
        UPDATE raypac_entries
        SET estado_envio_equipos = 'RECIBIDO', updated_at = CURRENT_TIMESTAMP
        WHERE id = %s
    """, (id,))
    db.commit()

    log_action(user['id'], "RECEPCIONAR", "raypac_entries", id, None,
              f"Equipo recepcionado en DML - Remito: {entry['numero_remito']}")

    flash("✅ Equipo recepcionado correctamente en DML.", "success")
    return redirect(url_for("raypac.raypac_view", id=id))
