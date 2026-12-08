import re
from datetime import UTC, date, datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from CODIGO_FUENTE.decorators import (
    get_current_user,
    log_action,
    login_required,
    role_required,
)
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services.avisos import ids_sin_ver, marcar_visto, reiniciar_vistos
from CODIGO_FUENTE.services.mail import get_destinatarios, send_mail
from CODIGO_FUENTE.services.stock import (
    actualizar_estado_alerta_stock,
    ajustar_stock_ubicacion,
)
from CODIGO_FUENTE.services.ubicacion_fisica import (
    SIN_UBICACION,
    UBICACION_FISICA_MAX,
    normalizar_ubicacion_fisica,
)

envios_bp = Blueprint("envios", __name__, url_prefix="/envios")


@envios_bp.route("")
@login_required
@role_required("ADMIN", "RAYPAC", "DML_REPUESTOS", "DML_ST")
def envios_list():
    user = get_current_user()
    db = get_db()

    # ?estado=todos muestra también los recibidos, ?estado=pendientes los oculta.
    # #402: sin parámetro, RAYPAC ve todo (su historial de envíos: con solo
    # los pendientes, lo que DML ya recibió desaparecía y la lista quedaba en
    # 0); DML ve solo lo pendiente, que es su bandeja de trabajo.
    estado = request.args.get("estado")
    if estado in ("todos", "pendientes"):
        mostrar_recibidos = estado == "todos"
    else:
        mostrar_recibidos = user["role"] == "RAYPAC"

    # Estos fragmentos son fijos (no vienen del usuario): el parámetro de la
    # URL solo elige cuál de los dos usar, así que no hay riesgo de inyección SQL.
    filtro_repuestos = "" if mostrar_recibidos else "WHERE COALESCE(e.estado_envio, '') <> 'RECIBIDO'"
    filtro_maquinas = "" if mostrar_recibidos else (
        "AND NOT (f.fecha_entrega_cliente IS NOT NULL "
        "OR (f.numero_remito_salida IS NULL AND COALESCE(r.estado_envio_equipos, '') = 'RECIBIDO'))"
    )

    envios_repuestos = db.execute(
        f"""
        SELECT e.*,
               'REPUESTO' as tipo_envio,
               (SELECT COUNT(*) FROM envios_repuestos_detalles d WHERE d.envio_id = e.id) AS items_count
        FROM envios_repuestos e
        {filtro_repuestos}
        ORDER BY e.created_at DESC
        """
    ).fetchall()

    envios_maquinas = db.execute(
        f"""
        SELECT
            r.id,
            'MAQUINA' as tipo_envio,
            r.numero_remito,
            r.fecha_recepcion as fecha_envio,
            NULL as fecha_recepcion,
            CASE
                WHEN f.fecha_entrega_cliente IS NOT NULL THEN 'ENTREGADO'
                WHEN f.numero_remito_salida IS NOT NULL THEN 'EN_TRANSITO_VUELTA'
                WHEN r.estado_envio_equipos = 'RECIBIDO' THEN 'RECIBIDO'
                WHEN r.estado_envio_equipos = 'ENVIADO' THEN 'ENVIADO'
                ELSE 'PENDIENTE'
            END as estado_envio,
            NULL as tipo_entrega,
            r.cliente || ' - ' || r.modelo_maquina as numero_remito_display,
            r.frozen_at as created_at,
            1 as items_count
        FROM raypac_entries r
        LEFT JOIN LATERAL (
            SELECT * FROM dml_fichas
            WHERE raypac_id = r.id
            ORDER BY created_at DESC
            LIMIT 1
        ) f ON TRUE
        WHERE r.is_frozen = TRUE
        {filtro_maquinas}
        ORDER BY r.frozen_at DESC
        """
    ).fetchall()

    # Ordenar cada lista por fecha de creación descendente por separado
    def _sort_key(x):
        # Normaliza: envios_repuestos.created_at es TIMESTAMPTZ (datetime
        # CON zona horaria), pero raypac_entries.frozen_at (usado como
        # created_at para envíos de máquina) es DATE (sin hora ni zona).
        # Python no permite comparar un datetime "aware" con uno "naive",
        # así que todo se homogeneiza acá a datetime con tz UTC.
        val = x['created_at']
        if val is None:
            return datetime.min.replace(tzinfo=UTC)
        if isinstance(val, datetime):
            if val.tzinfo is not None:
                return val
            return val.replace(tzinfo=UTC)
        if isinstance(val, date):
            return datetime.combine(val, datetime.min.time(), tzinfo=UTC)
        return datetime.min.replace(tzinfo=UTC)

    envios_repuestos = sorted(envios_repuestos, key=_sort_key, reverse=True)
    envios_maquinas = sorted(envios_maquinas, key=_sort_key, reverse=True)
    return render_template(
        "envios_list.html",
        envios_repuestos=envios_repuestos,
        envios_maquinas=envios_maquinas,
        mostrar_recibidos=mostrar_recibidos,
        # #170: filas que este usuario todavía no vio (resaltadas en la tabla)
        sin_ver={"MAQUINA": ids_sin_ver(user, "MAQUINA"), "REPUESTO": ids_sin_ver(user, "REPUESTO")},
    )
def _stock_raypac(db):
    return db.execute(
        """
        SELECT m.codigo_repuesto, m.item, COALESCE(su.cantidad, 0) AS cantidad
        FROM matriz_repuestos m
        LEFT JOIN stock_ubicaciones su ON su.codigo_repuesto = m.codigo_repuesto AND su.ubicacion = 'RAYPAC'
        ORDER BY m.codigo_repuesto
        """
    ).fetchall()


def _envio_editable(envio):
    """Un envío se edita mientras sigue en RAYPAC (#57): una vez freezado
    (salió de RAYPAC) solo un ADMIN puede volverlo a preparación."""
    return envio['estado_envio'] == 'PREPARACION' and not envio['is_frozen']


def _normalizar_remito(db, texto, envio_id=None):
    """Valida y completa un remito de envío de repuestos.

    Devuelve (numero_remito, None) o (None, mensaje de error). Acepta solo los
    dígitos (se completa a 00001-XXXXXXXX) o el formato completo. No se puede
    repetir en otro envío de repuestos (envio_id excluye al propio), pero sí
    coincidir con el de un ingreso de máquina: viajan juntos (#338).
    """
    texto = (texto or "").strip()
    if re.match(r'^\d{1,8}$', texto):
        numero_remito = f"00001-{texto.zfill(8)}"  # 8 dígitos del lado derecho
    elif re.match(r'^\d{4,5}-\d{8}$', texto):
        numero_remito = texto
    else:
        return None, ("⚠️ Formato de remito inválido. Ingresa solo los dígitos del remito (ej: 4222 o 2568) "
                      "o el formato completo #####-######## (ej: 00001-00004222).")

    existe = db.execute(
        "SELECT id FROM envios_repuestos WHERE numero_remito = %s AND id <> %s",
        (numero_remito, envio_id or 0)
    ).fetchone()
    if existe:
        return None, f"⚠️ El número de remito {numero_remito} ya existe en otro envío de repuestos."
    return numero_remito, None


def _leer_form_envio(db, stock, envio_id=None):
    """Valida el form de envios_form.html (alta y edición).

    Devuelve (numero_remito, tipo_entrega, seleccionados) o None si hay un
    error, que ya queda flasheado. El remito es opcional (#338): sin remito el
    envío queda como borrador y se pide al freezar. envio_id excluye al propio
    envío del chequeo de remito duplicado al editar.
    """
    tipo_entrega = request.form.get("tipo_entrega", "REPUESTOS")

    numero_remito = None
    numero_remito_input = (request.form.get("numero_remito") or "").strip()
    if numero_remito_input:
        numero_remito, error = _normalizar_remito(db, numero_remito_input, envio_id)
        if error:
            flash(error, "error")
            return None
        if numero_remito != numero_remito_input:
            flash(f"📋 Remito auto-completado: {numero_remito}", "info")

    seleccionados = []

    # Procesar repuestos de la tabla principal
    for row in stock:
        qty_raw = (request.form.get(f"qty_{row['codigo_repuesto']}") or "0").strip()
        try:
            qty = int(qty_raw or 0)
        except ValueError:
            qty = 0
        if qty > 0:
            # Sin descripción propia: la de la matriz se lee con un JOIN al mostrarlo
            seleccionados.append((row['codigo_repuesto'], None, qty))

    # Procesar repuestos adicionales (no listados). Un código que ya está en
    # la lista (= en la matriz) o repetido acá partiría el mismo repuesto en
    # varios renglones del envío (#285): se rechaza, mismo control que el
    # popup de envios_form.html por si se saltea el JS.
    codigos_lista = {row['codigo_repuesto'] for row in stock}
    codigos_adicionales = set()
    es_raypac = get_current_user()['role'] == 'RAYPAC'
    for key in request.form.keys():
        if key.startswith('codigo_adicional_'):
            idx = key.replace('codigo_adicional_', '')
            codigo = request.form.get(f'codigo_adicional_{idx}', '').strip().upper()
            descripcion = request.form.get(f'descripcion_adicional_{idx}', '').strip()
            cantidad = request.form.get(f'cantidad_adicional_{idx}', '0').strip()

            try:
                qty = int(cantidad or 0)
            except ValueError:
                qty = 0

            if not codigo:
                continue
            # Los códigos nuevos los da de alta solo DML (pedido de David):
            # RAYPAC no puede mandar repuestos fuera de la lista.
            if es_raypac:
                flash(f"⚠️ El código {codigo} no está en la lista de repuestos. Pedile a DML que lo dé de alta y después cargalo en el envío.", "error")
                return None
            if codigo in codigos_lista:
                flash(f"⚠️ El código {codigo} ya existe en la lista de repuestos: cargá la cantidad en su renglón, no como repuesto no listado.", "error")
                return None
            if codigo in codigos_adicionales:
                flash(f"⚠️ El código {codigo} está repetido en los repuestos no listados: cargalo una sola vez con la cantidad total.", "error")
                return None
            codigos_adicionales.add(codigo)

            if qty > 0:
                seleccionados.append((codigo, descripcion or f"Repuesto {codigo}", qty))

    if not seleccionados:
        flash("Selecciona al menos un repuesto con cantidad mayor a 0.", "error")
        return None

    return numero_remito, tipo_entrega, seleccionados


def _valores_desde_request(stock):
    """Lo que el usuario ya había cargado, para no perderlo si el form vuelve con error."""
    adicionales = []
    for key in request.form.keys():
        if key.startswith('codigo_adicional_'):
            idx = key.replace('codigo_adicional_', '')
            adicionales.append((
                request.form.get(f'codigo_adicional_{idx}', ''),
                request.form.get(f'descripcion_adicional_{idx}', ''),
                request.form.get(f'cantidad_adicional_{idx}', ''),
            ))
    return {
        "numero_remito": request.form.get("numero_remito", ""),
        "cantidades": {
            row['codigo_repuesto']: request.form.get(f"qty_{row['codigo_repuesto']}", "")
            for row in stock
        },
        "adicionales": adicionales,
    }


def _valores_desde_envio(envio, detalles, stock):
    """Precarga del form al editar: los códigos de la lista van a su renglón,
    el resto a "Agregar Repuesto No Listado"."""
    codigos_lista = {row['codigo_repuesto'] for row in stock}
    cantidades = {}
    adicionales = []
    for det in detalles:
        if det['codigo_repuesto'] in codigos_lista:
            cantidades[det['codigo_repuesto']] = cantidades.get(det['codigo_repuesto'], 0) + det['cantidad']
        else:
            adicionales.append((det['codigo_repuesto'], det['descripcion'] or '', det['cantidad']))
    # #338: un borrador no tiene remito; vacío, no "None"
    return {"numero_remito": envio['numero_remito'] or "", "cantidades": cantidades, "adicionales": adicionales}


def _guardar_detalles(db, envio_id, seleccionados):
    # IMPORTANTE: NO descontamos stock de RAYPAC (ellos no controlan stock desde este software)
    for codigo, descripcion, qty in seleccionados:
        db.execute(
            "INSERT INTO envios_repuestos_detalles (envio_id, codigo_repuesto, cantidad, descripcion) VALUES (%s, %s, %s, %s)",
            (envio_id, codigo, qty, descripcion)
        )


@envios_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def envios_new():
    user = get_current_user()
    db = get_db()
    stock_raypac = _stock_raypac(db)

    if request.method == "POST":
        try:
            datos = _leer_form_envio(db, stock_raypac)
            if not datos:
                return render_template("envios_form.html", stock=stock_raypac, envio=None,
                                       valores=_valores_desde_request(stock_raypac))
            numero_remito, tipo_entrega, seleccionados = datos

            fecha_envio = datetime.now().strftime("%Y-%m-%d")

            # Arranca en preparación y sin freezar (#57): RAYPAC lo puede
            # corregir hasta que lo marca como enviado (envios_freeze).
            row = db.execute(
                """INSERT INTO envios_repuestos
                   (numero_remito, fecha_envio, tipo_entrega, estado_envio, is_frozen)
                   VALUES (%s, %s, %s, 'PREPARACION', FALSE)
                   RETURNING id""",
                (numero_remito, fecha_envio, tipo_entrega)
            ).fetchone()
            envio_id = row['id']
            _guardar_detalles(db, envio_id, seleccionados)
            db.commit()

            log_action(user['id'], "CREATE", "envios_repuestos", envio_id, None,
                      f"Remito {numero_remito or '(borrador sin remito)'} con {len(seleccionados)} items")

            if numero_remito:
                flash(f"Envío {numero_remito} guardado en preparación. Revisalo y, cuando salga de RAYPAC, "
                      "tocá \"Freezar y marcar como enviado\".", "success")
            else:
                flash("Envío guardado como borrador, sin remito. Podés seguir editándolo; el remito se pide "
                      "al tocar \"Freezar y marcar como enviado\".", "success")
            return redirect(url_for("envios.envios_view", id=envio_id))
        except Exception as e:
            db.rollback()
            flash(f"Error al generar envío: {e}", "error")
            return render_template("envios_form.html", stock=stock_raypac, envio=None,
                                   valores=_valores_desde_request(stock_raypac))

    return render_template("envios_form.html", stock=stock_raypac, envio=None,
                           valores={"numero_remito": "", "cantidades": {}, "adicionales": []})


@envios_bp.route("/<int:id>")
@login_required
@role_required("ADMIN", "RAYPAC", "DML_REPUESTOS", "DML_ST")
def envios_view(id):
    db = get_db()
    envio = db.execute("SELECT * FROM envios_repuestos WHERE id = %s", (id,)).fetchone()
    if not envio:
        flash("Envío no encontrado.", "error")
        return redirect(url_for("envios.envios_list"))
    # Campanita de DML (#170): abrir el detalle saca el envío de "sin ver"
    marcar_visto(get_current_user(), "REPUESTO", id)
    # #309 (c): con la ubicación actual del código en DML, para precargarla
    # en la recepción.
    detalles = db.execute(
        """
        SELECT d.*, m.item, su.codigo_ubicacion_fisica AS ubicacion_fisica_dml
        FROM envios_repuestos_detalles d
        LEFT JOIN matriz_repuestos m ON m.codigo_repuesto = d.codigo_repuesto
        LEFT JOIN stock_ubicaciones su ON su.codigo_repuesto = d.codigo_repuesto AND su.ubicacion = 'DML'
        WHERE d.envio_id = %s
        ORDER BY d.codigo_repuesto
        """,
        (id,)
    ).fetchall()
    rol = get_current_user()['role']
    recibido = envio['estado_envio'] == 'RECIBIDO' or bool(envio['fecha_recepcion_dml'])
    en_preparacion = _envio_editable(envio)
    puede_recibir = not recibido and not en_preparacion and rol in ('ADMIN', 'DML_REPUESTOS', 'DML_ST')
    return render_template("envios_view.html", envio=envio, detalles=detalles,
                           recibido=recibido, en_preparacion=en_preparacion,
                           puede_recibir=puede_recibir,
                           puede_editar=en_preparacion and rol in ('ADMIN', 'RAYPAC'),
                           puede_desfreezar=envio['is_frozen'] and not recibido and rol == 'ADMIN')


@envios_bp.route("/<int:id>/confirmar", methods=["POST"])
@login_required
@role_required("ADMIN", "DML_REPUESTOS", "DML_ST")
def envios_confirmar(id):
    user = get_current_user()
    db = get_db()
    # FOR UPDATE: si llegan dos confirmaciones a la vez (doble click, dos
    # personas), la segunda espera a que termine la primera y ya lo ve
    # RECIBIDO - sin esto el stock se sumaría dos veces.
    envio = db.execute("SELECT * FROM envios_repuestos WHERE id = %s FOR UPDATE", (id,)).fetchone()
    if not envio:
        flash("Envío no encontrado.", "error")
        return redirect(url_for("envios.envios_list"))

    if envio['estado_envio'] == 'RECIBIDO' or envio['fecha_recepcion_dml']:
        db.rollback()
        flash("El envío ya fue confirmado.", "warning")
        return redirect(url_for("envios.envios_view", id=id))

    if _envio_editable(envio):
        db.rollback()
        flash("El envío todavía está en preparación en RAYPAC: no se puede recibir hasta que lo marquen como enviado.", "warning")
        return redirect(url_for("envios.envios_view", id=id))

    detalles = db.execute(
        """SELECT d.*, m.item
           FROM envios_repuestos_detalles d
           LEFT JOIN matriz_repuestos m ON m.codigo_repuesto = d.codigo_repuesto
           WHERE d.envio_id = %s
           ORDER BY d.codigo_repuesto""",
        (id,)
    ).fetchall()
    if not detalles:
        db.rollback()
        flash("No hay detalles de repuestos para este envío.", "error")
        return redirect(url_for("envios.envios_view", id=id))

    # Cantidad que DML contó de cada renglón (#57). El campo viene precargado
    # con la del remito; si falta (form viejo) se toma esa misma.
    recibidos = {}
    for det in detalles:
        valor = (request.form.get(f"recibido_{det['id']}") or str(det['cantidad'])).strip()
        try:
            recibidos[det['id']] = int(valor)
        except ValueError:
            recibidos[det['id']] = -1
        if recibidos[det['id']] < 0:
            db.rollback()
            flash(f"Cantidad recibida inválida para {det['codigo_repuesto']}.", "error")
            return redirect(url_for("envios.envios_view", id=id))

    # Los códigos nuevos los da de alta DML, no RAYPAC (pedido de David): de
    # cada repuesto no listado DML revisa el código y la descripción que cargó
    # RAYPAC antes de que entre a la matriz. Si lo corrige a un código que ya
    # existe, el stock se suma a ese y no se crea nada.
    revisados = {}
    for det in detalles:
        if det['item'] is not None or recibidos[det['id']] == 0:
            continue
        codigo = (request.form.get(f"codigo_{det['id']}") or det['codigo_repuesto']).strip()
        descripcion = (request.form.get(f"descripcion_{det['id']}") or det['descripcion'] or "").strip()
        if not codigo or not descripcion:
            db.rollback()
            flash(f"Completá el código y la descripción del repuesto no listado {det['codigo_repuesto']}.", "error")
            return redirect(url_for("envios.envios_view", id=id))
        existente = db.execute(
            "SELECT codigo_repuesto FROM matriz_repuestos WHERE UPPER(codigo_repuesto) = UPPER(%s)",
            (codigo,)
        ).fetchone()
        revisados[det['id']] = (existente['codigo_repuesto'] if existente else codigo, descripcion, not existente)

    # #309 (c): todo repuesto que entra al depósito queda con ubicación
    # física. Se pide en cada renglón con algo recibido; viene precargada si
    # el código ya tenía. Si el campo llega vacío se usa la que ya tenía el
    # código (ej. un no listado que DML corrigió a un código existente).
    ubicaciones = {}  # código final -> ubicación normalizada
    ubicaciones_cambiadas = 0
    for det in detalles:
        if recibidos[det['id']] == 0:
            continue
        codigo = revisados[det['id']][0] if det['id'] in revisados else det['codigo_repuesto']
        actual = db.execute(
            "SELECT codigo_ubicacion_fisica FROM stock_ubicaciones WHERE codigo_repuesto = %s AND ubicacion = 'DML'",
            (codigo,)
        ).fetchone()
        actual = normalizar_ubicacion_fisica(actual['codigo_ubicacion_fisica'] if actual else None)
        ubicacion = normalizar_ubicacion_fisica(request.form.get(f"ubicacion_{det['id']}"))
        if ubicacion == SIN_UBICACION:
            ubicacion = actual
        if ubicacion == SIN_UBICACION:
            db.rollback()
            flash(f"Falta la ubicación en el depósito de {codigo}: completala, o poné 0 en Recibido si no llegó.", "error")
            return redirect(url_for("envios.envios_view", id=id))
        if len(ubicacion) > UBICACION_FISICA_MAX:
            db.rollback()
            flash(f"La ubicación de {codigo} no puede tener más de {UBICACION_FISICA_MAX} caracteres.", "error")
            return redirect(url_for("envios.envios_view", id=id))
        if ubicaciones.get(codigo, ubicacion) != ubicacion:
            db.rollback()
            flash(f"{codigo} aparece en más de un renglón con ubicaciones distintas "
                  f"({ubicaciones[codigo]} y {ubicacion}): dejá una sola.", "error")
            return redirect(url_for("envios.envios_view", id=id))
        if codigo not in ubicaciones and ubicacion != actual:
            ubicaciones_cambiadas += 1
        ubicaciones[codigo] = ubicacion

    try:
        codigos_nuevos = []

        # Todo en una sola transacción: si un renglón falla no se suma nada
        # (antes cada renglón se commiteaba por separado y un error a mitad
        # de camino dejaba stock cargado con el envío todavía "en tránsito").
        for det in detalles:
            codigo = det['codigo_repuesto']
            qty = recibidos[det['id']]

            if det['id'] in revisados:
                codigo, descripcion, es_nuevo = revisados[det['id']]
                if es_nuevo:
                    # Alta en la matriz con lo que revisó DML; sin esto
                    # stock_ubicaciones rechaza el código por la FK.
                    numero = db.execute("SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM matriz_repuestos").fetchone()['n']
                    nuevo = db.execute(
                        """INSERT INTO matriz_repuestos
                           (numero, codigo_repuesto, item, cantidad_inicial, cantidad_actual, ubicacion)
                           VALUES (%s, %s, %s, 0, 0, 'DML')
                           ON CONFLICT (codigo_repuesto) DO NOTHING
                           RETURNING id""",
                        (numero, codigo, descripcion)
                    ).fetchone()
                    if nuevo:
                        codigos_nuevos.append((codigo, descripcion))
                # El renglón queda con el código final, así el detalle del
                # envío coincide con lo que entró al stock.
                db.execute(
                    "UPDATE envios_repuestos_detalles SET codigo_repuesto = %s, descripcion = %s WHERE id = %s",
                    (codigo, descripcion, det['id'])
                )

            if qty > 0:
                ajustar_stock_ubicacion(codigo, "DML", qty)
                db.execute(
                    """UPDATE stock_ubicaciones SET codigo_ubicacion_fisica = %s
                       WHERE codigo_repuesto = %s AND ubicacion = 'DML'""",
                    (ubicaciones[codigo], codigo)
                )

            db.execute(
                "UPDATE envios_repuestos_detalles SET cantidad_recibida = %s WHERE id = %s",
                (qty, det['id'])
            )

        db.execute(
            """UPDATE envios_repuestos
               SET estado_envio = 'RECIBIDO',
                   fecha_recepcion_dml = %s,
                   usuario_recepcion_id = %s,
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = %s""",
            (datetime.now().strftime("%Y-%m-%d"), user['id'], id)
        )
        db.commit()
    except Exception as e:
        db.rollback()
        flash(f"Error al confirmar envío: {e}", "error")
        return redirect(url_for("envios.envios_view", id=id))

    # A partir de acá la recepción ya está guardada: lo que falle (alertas,
    # mails) solo se loguea, no deshace nada. Se releen los renglones porque
    # los no listados pueden haber cambiado de código.
    if revisados:
        detalles = db.execute(
            """SELECT d.*, m.item
               FROM envios_repuestos_detalles d
               LEFT JOIN matriz_repuestos m ON m.codigo_repuesto = d.codigo_repuesto
               WHERE d.envio_id = %s
               ORDER BY d.codigo_repuesto""",
            (id,)
        ).fetchall()
    for codigo in {det['codigo_repuesto'] for det in detalles}:
        try:
            actualizar_estado_alerta_stock(codigo)
        except Exception as e:
            db.rollback()
            print(f"Error actualizando alerta de stock de {codigo}: {e}")

    diferencias = [det for det in detalles if recibidos[det['id']] != det['cantidad']]
    log_action(user['id'], "CONFIRM", "envios_repuestos", id, None,
               f"Recepción en DML ({len(diferencias)} diferencias con el remito, "
               f"{ubicaciones_cambiadas} ubicaciones cargadas o cambiadas)")

    _avisar_recepcion_a_raypac(envio, detalles, recibidos)
    # Sin mail de "código nuevo": el alta la acaba de revisar alguien de DML
    # en esta misma pantalla, el aviso no le contaba nada nuevo.
    if codigos_nuevos:
        for codigo, descripcion in codigos_nuevos:
            flash(f"Se dio de alta el código nuevo {codigo} ({descripcion}) en la matriz de repuestos.", "info")

    if diferencias:
        flash(f"Envío recibido con {len(diferencias)} diferencia(s) respecto del remito. "
              "El stock se cargó con lo recibido.", "warning")
    else:
        flash("Envío confirmado y stock actualizado.", "success")
    return redirect(url_for("envios.envios_view", id=id))


def _avisar_recepcion_a_raypac(envio, detalles, recibidos):
    """Mail a RAYPAC con lo recibido, marcando las diferencias con el remito."""
    try:
        lineas = []
        for det in detalles:
            descripcion = det['item'] or det['descripcion'] or ''
            recibido = recibidos[det['id']]
            linea = f"{det['codigo_repuesto']} - {descripcion}: remito {det['cantidad']}, recibido {recibido}"
            if recibido != det['cantidad']:
                linea = f"<strong style='color:#b02a37'>{linea} (DIFERENCIA)</strong>"
            lineas.append(f"<li>{linea}</li>")
        html_body = f"""
        <h3>Confirmación de recepción de repuestos</h3>
        <p>Remito: <strong>{envio['numero_remito']}</strong></p>
        <p>Fecha recepción: {datetime.now().strftime('%Y-%m-%d')}</p>
        <p>Detalle:</p>
        <ul>{''.join(lineas)}</ul>
        <p>Los repuestos fueron cargados en stock DML con las cantidades recibidas.</p>
        """
        for email in get_destinatarios("RECEPCION_REPUESTOS"):
            send_mail(email, f"Recepción remito {envio['numero_remito']} en DML", html_body)
    except Exception as e:
        print(f"Error enviando mail de recepción a Raypac: {e}")


@envios_bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def envios_edit(id):
    """Editar un envío en preparación: remito y repuestos completos (#57)."""
    user = get_current_user()
    db = get_db()

    envio = db.execute("SELECT * FROM envios_repuestos WHERE id = %s FOR UPDATE", (id,)).fetchone()
    if not envio:
        flash("Envío no encontrado.", "error")
        return redirect(url_for("envios.envios_list"))

    if not _envio_editable(envio):
        db.rollback()
        flash("Este envío ya salió de RAYPAC y está freezado. Para corregirlo, pedile a un ADMIN que lo desfreeze.", "warning")
        return redirect(url_for("envios.envios_view", id=id))

    stock_raypac = _stock_raypac(db)

    if request.method == "POST":
        try:
            datos = _leer_form_envio(db, stock_raypac, envio_id=id)
            if not datos:
                return render_template("envios_form.html", stock=stock_raypac, envio=envio,
                                       valores=_valores_desde_request(stock_raypac))
            numero_remito, tipo_entrega, seleccionados = datos

            db.execute(
                """UPDATE envios_repuestos
                   SET numero_remito = %s, tipo_entrega = %s, updated_at = CURRENT_TIMESTAMP
                   WHERE id = %s""",
                (numero_remito, tipo_entrega, id)
            )
            db.execute("DELETE FROM envios_repuestos_detalles WHERE envio_id = %s", (id,))
            _guardar_detalles(db, id, seleccionados)
            db.commit()

            log_action(user['id'], "UPDATE", "envios_repuestos", id,
                       f"Remito {envio['numero_remito'] or '(sin remito)'}",
                       f"Remito {numero_remito or '(sin remito)'} con {len(seleccionados)} items")

            flash("✅ Envío actualizado.", "success")
            return redirect(url_for("envios.envios_view", id=id))

        except Exception as e:
            db.rollback()
            flash(f"Error al actualizar envío: {e}", "error")
            return render_template("envios_form.html", stock=stock_raypac, envio=envio,
                                   valores=_valores_desde_request(stock_raypac))

    detalles = db.execute(
        "SELECT * FROM envios_repuestos_detalles WHERE envio_id = %s ORDER BY id",
        (id,)
    ).fetchall()
    db.rollback()  # libera el FOR UPDATE: en el GET no se escribe nada

    return render_template("envios_form.html", stock=stock_raypac, envio=envio,
                           valores=_valores_desde_envio(envio, detalles, stock_raypac))


@envios_bp.route("/<int:id>/freeze", methods=["POST"])
@login_required
@role_required("ADMIN", "RAYPAC")
def envios_freeze(id):
    """El envío salió de RAYPAC: se freeza y DML ya le puede dar ingreso (#57)."""
    user = get_current_user()
    db = get_db()

    envio = db.execute("SELECT * FROM envios_repuestos WHERE id = %s FOR UPDATE", (id,)).fetchone()
    if not envio:
        flash("Envío no encontrado.", "error")
        return redirect(url_for("envios.envios_list"))

    if not _envio_editable(envio):
        db.rollback()
        flash("El envío ya estaba marcado como enviado.", "warning")
        return redirect(url_for("envios.envios_view", id=id))

    # #338: el remito se confirma (o se carga, si era un borrador) al freezar
    numero_remito, error = _normalizar_remito(
        db, request.form.get("numero_remito") or envio['numero_remito'], id
    )
    if error:
        db.rollback()
        if not (request.form.get("numero_remito") or envio['numero_remito']):
            error = "⚠️ Para freezar el envío hace falta el número de remito."
        flash(error, "error")
        return redirect(url_for("envios.envios_view", id=id))

    try:
        # fecha_envio pasa a ser la de salida real, no la de cuando se cargó
        db.execute(
            """UPDATE envios_repuestos
               SET is_frozen = TRUE, estado_envio = 'ENVIADO', fecha_envio = %s, numero_remito = %s,
                   updated_at = CURRENT_TIMESTAMP
               WHERE id = %s""",
            (datetime.now().strftime("%Y-%m-%d"), numero_remito, id)
        )
        # Si había vuelto a preparación y sale de nuevo, es un envío nuevo
        # para la campanita de DML (#170): se le vuelve a mostrar a todos.
        reiniciar_vistos("REPUESTO", id)
        db.commit()

        log_action(user['id'], "FREEZE", "envios_repuestos", id, "PREPARACION", f"ENVIADO, remito {numero_remito}")

        _avisar_envio_despachado({**dict(envio), "numero_remito": numero_remito})
        flash("🔒 Envío freezado y marcado como enviado. DML ya le puede dar ingreso.", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error al marcar el envío como enviado: {e}", "error")
    return redirect(url_for("envios.envios_view", id=id))


def _avisar_envio_despachado(envio):
    """Aviso de nuevo envío a Notificaciones (#280). Se manda al freezar y no
    al crear: hasta que sale de RAYPAC el envío todavía puede cambiar (#57).
    Si falla, no rompe el freeze."""
    try:
        detalles = get_db().execute(
            """SELECT d.codigo_repuesto, d.cantidad, COALESCE(m.item, d.descripcion, '') AS item
               FROM envios_repuestos_detalles d
               LEFT JOIN matriz_repuestos m ON m.codigo_repuesto = d.codigo_repuesto
               WHERE d.envio_id = %s
               ORDER BY d.codigo_repuesto""",
            (envio['id'],)
        ).fetchall()
        items_html = "".join(
            f"<li>{d['codigo_repuesto']} - {d['item']} x {d['cantidad']}</li>" for d in detalles
        )
        html = f"""
        <h3>📦 Nuevo envío de repuestos</h3>
        <p>Remito: <strong>{envio['numero_remito']}</strong></p>
        <p>Tipo de entrega: {envio['tipo_entrega']}</p>
        <ul>{items_html}</ul>
        """
        for email in get_destinatarios("NUEVO_INGRESO"):
            send_mail(email, f"📦 Nuevo envío {envio['numero_remito']}", html)
    except Exception as e:
        print(f"Error enviando aviso de nuevo envío: {e}")


@envios_bp.route("/<int:id>/unfreeze", methods=["POST"])
@login_required
@role_required("ADMIN")
def envios_unfreeze(id):
    """Desfreezar un envío que volvió a RAYPAC antes de llegar a DML: vuelve a
    preparación y RAYPAC lo puede corregir (solo ADMIN con código)."""
    user = get_current_user()
    db = get_db()

    envio = db.execute("SELECT * FROM envios_repuestos WHERE id = %s FOR UPDATE", (id,)).fetchone()
    if not envio:
        flash("Envío no encontrado.", "error")
        return redirect(url_for("envios.envios_list"))

    # Recibido = el stock de DML ya se cargó con estos números: no se toca más
    if envio['estado_envio'] == 'RECIBIDO' or envio['fecha_recepcion_dml']:
        db.rollback()
        flash("El envío ya fue recibido en DML y no se puede desfreezar.", "error")
        return redirect(url_for("envios.envios_view", id=id))

    if not envio['is_frozen']:
        db.rollback()
        flash("El envío no está freezado.", "warning")
        return redirect(url_for("envios.envios_view", id=id))

    # Verificar código de desfreeze (últimos 4 dígitos del remito)
    codigo = request.form.get("unfreeze_code", "").strip()
    remito_digitos = envio['numero_remito'][-4:]

    if codigo != remito_digitos:
        db.rollback()
        flash("❌ Código incorrecto. Ingresa los últimos 4 dígitos del remito.", "error")
        return redirect(url_for("envios.envios_view", id=id))

    try:
        db.execute(
            """UPDATE envios_repuestos
               SET is_frozen = FALSE, estado_envio = 'PREPARACION', updated_at = CURRENT_TIMESTAMP
               WHERE id = %s""",
            (id,)
        )
        db.commit()

        log_action(user['id'], "UNFREEZE", "envios_repuestos", id, "ENVIADO", "PREPARACION")

        flash("🔓 Envío desfreezado: volvió a preparación y RAYPAC ya lo puede corregir.", "success")
        return redirect(url_for("envios.envios_view", id=id))

    except Exception as e:
        db.rollback()
        flash(f"Error al descongelar envío: {e}", "error")
        return redirect(url_for("envios.envios_view", id=id))
