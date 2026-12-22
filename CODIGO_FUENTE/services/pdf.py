import os
import re
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import (
    CondPageBreak,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from CODIGO_FUENTE.config import BASE_DIR, PARTES_EQUIPO
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services.fechas import fecha_ddmmaaaa
from CODIGO_FUENTE.services.manual import manual_de
from CODIGO_FUENTE.services.numeracion import formato_ficha
from CODIGO_FUENTE.services.partes import ordenar_partes, repuestos_por_parte
from CODIGO_FUENTE.services.ubicacion_fisica import SIN_UBICACION

# Mismo logo que usa la navbar de la app (INTERFAZ/static/logo.png) - #263.
LOGO_PATH = os.path.join(BASE_DIR, "INTERFAZ", "static", "logo.png")


def _cell(text, style):
    """Envuelve el valor de una celda en un Paragraph para que reportlab haga
    word-wrap dentro del ancho de columna. Texto plano en una Table de
    reportlab NO hace wrap por sí solo - si no entra en el ancho de la
    columna, se superpone con la celda de al lado en vez de bajar de
    renglón (#263 - reportado con "MOTOR DE ARRASTRE", "RUEDA DE ARRASTRE",
    y el estado nuevo del #260, más largo que el resto)."""
    valor = "" if text is None else str(text)
    return Paragraph(xml_escape(valor), style)


# #410: el cliente pidió agrandar el logo (antes 1.1in). Con 1.7in el nombre
# de la empresa (5.5in en una línea, cuerpo 14) ya no entra al lado: pasa a
# 2 líneas (corte a mano) en una columna de 5.3in, centrado con el logo.
LOGO_ANCHO = 1.7 * inch


def _logo_dml():
    """Logo de DML reescalado y recomprimido para embeberlo en un PDF, o None.

    Ese archivo pesa ~480KB (resolución pensada para la navbar) - se reescala
    a un tamaño chico y se recomprime a JPEG, si no cada PDF quedaba +600KB
    más pesado por una imagen que en la hoja se ve del tamaño de una
    estampilla. Si el archivo no está o algo falla al procesarlo, se sigue
    sin el logo en vez de romper la descarga del PDF.
    """
    try:
        if not os.path.exists(LOGO_PATH):
            return None
        pil_logo = PILImage.open(LOGO_PATH).convert("RGB")
        ancho_px = 510  # #410: logo más grande (antes 330 px / 1.1in)
        alto_px = round(ancho_px * pil_logo.height / pil_logo.width)
        pil_logo = pil_logo.resize((ancho_px, alto_px), PILImage.LANCZOS)
        logo_buffer = BytesIO()
        pil_logo.save(logo_buffer, format="JPEG", quality=88)
        logo_buffer.seek(0)
        return Image(logo_buffer, width=LOGO_ANCHO, height=LOGO_ANCHO * alto_px / ancho_px)
    except Exception:
        return None


def _fila_empresa(empresa_style):
    """#332: nombre de la empresa en cuerpo 14 y negrita, a la izquierda del
    logo y en la misma fila, por encima del recuadro del encabezado (puesto
    al lado del título, el logo cortaba el recuadro - pedido de Facu, #263).
    Sin logo, va solo. La comparten la ficha y el pedido de repuestos (#374)."""
    # #410: corte a mano (si no, el wrap dejaba "SRL" solo en la 2da línea)
    empresa = Paragraph("SERVICIO TECNICO<br/>DML ELECTRICIDAD INDUSTRIAL SRL", empresa_style)
    fila = Table([[empresa, _logo_dml() or ""]], colWidths=[5.3*inch, 1.8*inch])
    fila.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('ALIGN', (1, 0), (1, 0), 'RIGHT'),
        ('LEFTPADDING', (0, 0), (0, 0), 0),
    ]))
    return fila


def generar_pdf_ficha(ficha_id: int) -> bytes:
    """Genera un PDF con la ficha de reparación completa - idéntico a la vista web.
    Función canónica de generación de PDF de ficha, usada por todos los
    endpoints que necesitan el PDF (issue #75). Reemplaza a las antiguas
    generar_ficha_pdf, generate_ficha_pdf y generate_ficha_pdf_new.
    """
    db = get_db()

    # Obtener datos de la ficha
    ficha = db.execute("SELECT * FROM dml_fichas WHERE id = %s", (ficha_id,)).fetchone()
    if not ficha:
        return None

    raypac = db.execute("SELECT * FROM raypac_entries WHERE id = %s", (ficha['raypac_id'],)).fetchone()
    es_otra = bool(raypac) and (raypac['modelo_maquina'] or "").startswith("OTRA: ")  # #340: cargador, batería suelta
    # #409: en el orden de la ficha modelo del cliente, igual que en pantalla
    partes = ordenar_partes(db.execute("SELECT * FROM dml_partes WHERE ficha_id = %s", (ficha_id,)).fetchall())
    repuestos = db.execute("SELECT * FROM dml_repuestos WHERE ficha_id = %s ORDER BY id", (ficha_id,)).fetchall()
    por_parte = repuestos_por_parte(repuestos)  # #431

    # Crear PDF
    buffer = BytesIO()
    # #263: margen de 1,5 cm al borde en los 4 lados (pedido de David)
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=1.5*cm, bottomMargin=1.5*cm, leftMargin=1.5*cm, rightMargin=1.5*cm)
    story = []

    styles = getSampleStyleSheet()
    heading_style = ParagraphStyle('HeadingBox', parent=styles['Heading2'], fontSize=11,
                                   textColor=colors.darkblue, spaceAfter=3, fontName='Helvetica-Bold')
    normal_style = ParagraphStyle('Normal', parent=styles['Normal'], fontSize=9)
    small_style = ParagraphStyle('Small', parent=styles['Normal'], fontSize=8)
    # Estilos de celda para _cell() - reemplazan el texto plano del resto de
    # las tablas para que hagan wrap en vez de superponerse (#263).
    cell_style = ParagraphStyle('Cell', parent=styles['Normal'], fontSize=8.5, leading=10)
    cell_style_bold = ParagraphStyle('CellBold', parent=cell_style, fontName='Helvetica-Bold')
    parts_header_style = ParagraphStyle('PartsHeader', parent=cell_style_bold, fontSize=8.5)
    parts_cell_style = ParagraphStyle('PartsCell', parent=styles['Normal'], fontSize=8, leading=9.5)
    rep_cell_style = ParagraphStyle('RepCell', parent=parts_cell_style, alignment=TA_CENTER)
    rep_desc_style = ParagraphStyle('RepDesc', parent=parts_cell_style)  # #332: descripción a la izquierda
    # #332: nombre de la empresa en cuerpo 14
    empresa_style = ParagraphStyle('Empresa', parent=styles['Normal'], fontSize=14, leading=17,
                                   fontName='Helvetica-Bold')

    # ENCABEZADO: N° Ficha | número | INFORME DML SOBRE EL EQUIPO REPARADO
    # (#332: antes "EN REVISIÓN" - pedido del cliente)
    header_data = [[
        Paragraph("<b>N° Ficha</b>", small_style),
        Paragraph(f"<b>{formato_ficha(ficha['numero_ficha'])}</b>", small_style),  # #407
        Paragraph("<b>INFORME DML SOBRE EL<br/>EQUIPO REPARADO</b>", ParagraphStyle('Centered', parent=small_style, alignment=1))
    ]]
    # Ancho total de 7.1in: deja hueco visible dentro del frame de ~7.32in que
    # dejan los márgenes de 1.5cm (#263) - mismo ancho total que el resto de
    # las tablas más abajo, para que todo el PDF quede alineado al mismo
    # margen en los 4 lados.
    header_table = Table(header_data, colWidths=[1.4*inch, 1.4*inch, 4.3*inch])
    header_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (1, 0), 'CENTER'),
        ('ALIGN', (2, 0), (2, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTSIZE', (0, 0), (-1, -1), 9),
    ]))

    # Empresa + logo de DML arriba, en su propia fila por encima del recuadro
    # del título (ver _fila_empresa y _logo_dml).
    story.append(_fila_empresa(empresa_style))
    story.append(Spacer(1, 0.08*inch))

    story.append(header_table)
    # #410: sin el subtítulo "Servicio Técnico" (ya está en el nombre de arriba)
    story.append(Spacer(1, 0.15*inch))

    # INFORMACIÓN GENERAL (IZQUIERDA) + ESTADO DEL EQUIPO (DERECHA)
    # #263: valores envueltos con _cell() - texto como el estado nuevo del
    # #260 ("A LA ESPERA DE APROBACIÓN DE PRESUPUESTO") no entraba en una
    # sola línea de 2.2in y se superponía con la columna de al lado.
    info_rows = [
        [_cell("Ficha N°:", cell_style_bold), _cell(formato_ficha(ficha['numero_ficha']), cell_style)],
        [_cell("Ticket N°:", cell_style_bold), _cell(ficha['numero_ticket'] or "", cell_style)],
        [_cell("Fecha Ingreso DML:", cell_style_bold), _cell(fecha_ddmmaaaa(ficha['fecha_ingreso']), cell_style)],
        [_cell("Fecha Egreso DML:", cell_style_bold), _cell(fecha_ddmmaaaa(ficha['fecha_egreso']), cell_style)],
        [_cell("Técnico Responsable:", cell_style_bold), _cell(ficha['tecnico_resp'] or "", cell_style)],
        [_cell("Estado:", cell_style_bold), _cell(ficha['estado_reparacion'], cell_style)],
    ]

    if raypac:
        info_rows.extend([
            [_cell("Fecha recepción Raypac:", cell_style_bold), _cell(fecha_ddmmaaaa(raypac['fecha_recepcion']), cell_style)],
            [_cell("Cliente:", cell_style_bold), _cell(raypac['cliente'] or "", cell_style)],
            [_cell("N° Serie:", cell_style_bold), _cell(raypac['numero_serie'] or "", cell_style)],
            [_cell("Modelo:", cell_style_bold), _cell(raypac['modelo_maquina'] or "", cell_style)],
            [_cell("Comercial responsable:", cell_style_bold), _cell(raypac['comercial'] or "", cell_style)],
            [_cell("Batería N°:", cell_style_bold), _cell(raypac['numero_bateria'] or "", cell_style)],
            [_cell("Cargador N°:", cell_style_bold), _cell(raypac['numero_cargador'] or "", cell_style)],
        ])
        # #340: con el modelo OTRA (cargador, batería suelta) el tipo de máquina no aplica
        if not es_otra:
            info_rows.insert(len(info_rows) - 3,  # después de Modelo, como antes
                             [_cell("Tipo Máquina:", cell_style_bold), _cell(raypac['tipo_maquina'] or "", cell_style)])

    # #263: antes esta tabla iba lado a lado con la de "partes" (ver más
    # abajo), compartiendo fila por fila - pero cada una tiene su propia
    # cantidad de renglones y su propia altura de fila (las de "partes" que
    # ocupan 2 líneas por el word-wrap quedan más altas que las de acá), así
    # que los renglones de las dos tablas no coincidían entre sí y quedaba
    # visualmente desprolijo/desproporcionado. Pasan a ir una abajo de la
    # otra, cada una con su propio ancho completo - sin ese problema de
    # alineación entre dos tablas independientes.
    story.append(Paragraph("INFORMACIÓN GENERAL", heading_style))
    info_table = Table(info_rows, colWidths=[2.2*inch, 4.9*inch])
    info_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, -1), colors.white),
    ]))
    story.append(info_table)
    story.append(Spacer(1, 0.15*inch))

    # ESTADO DEL EQUIPO (partes). #263: nombres como "MOTOR DE ARRASTRE"/
    # "RUEDA DE ARRASTRE" no entraban en 1.2in de ancho en una sola línea -
    # _cell() los envuelve para que bajen de renglón en vez de superponerse
    # con la columna "Estado" (y ahora, en su propia tabla de ancho
    # completo, ni siquiera hace falta que bajen de línea).
    story.append(Paragraph("ESTADO DEL EQUIPO", heading_style))
    # #430: dos estados por parte: el del ticket (cómo llegó) y el actual.
    parts_rows = [[_cell("PARTE", parts_header_style), _cell("Estado de ticket", parts_header_style),
                   _cell("Estado actual", parts_header_style), _cell("Repuesto", parts_header_style)]]
    if partes:
        for p in partes:
            if p['nombre_parte'] == "OTROS":
                # #330: texto libre. Paragraph lo envuelve; los saltos de línea
                # se pasan a <br/> (escapando antes el resto del texto).
                ticket_cell = Paragraph(xml_escape(p['estado_ticket'] or "").replace("\n", "<br/>"), parts_cell_style)
                estado_cell = Paragraph(xml_escape(p['estado'] or "").replace("\n", "<br/>"), parts_cell_style)
            else:
                # Fichas de la carga histórica: sin ticket, sin estado de ticket
                ticket_cell = _cell(p['estado_ticket'] or "—", parts_cell_style)
                estado_cell = _cell(p['estado'] or "POR INSPECCIONAR", parts_cell_style)
            # #431: solo el código, uno por renglón. Las cantidades y los de
            # "Otros" están en la tabla REPUESTOS COLOCADOS.
            codigos = [r['codigo_repuesto'] for r in por_parte.get(p['nombre_parte'], [])]
            repuesto_cell = Paragraph("<br/>".join(xml_escape(c) for c in codigos), parts_cell_style)
            parts_rows.append([
                _cell(p['nombre_parte'] or "", parts_cell_style),
                ticket_cell,
                estado_cell,
                repuesto_cell,
            ])
    else:
        for _parte in PARTES_EQUIPO:  # #409: una fila vacía por parte
            parts_rows.append([_cell("", parts_cell_style) for _ in range(4)])

    # #409: con 24 partes la tabla puede seguir en la hoja 2: repite el encabezado
    # #430/#431: anchos medidos con stringWidth a 8 pt + 12 pt de padding: la
    # parte más larga ("PLATINA DE RUEDA DE ARRASTRE") necesita 2,06in, el estado
    # más largo ("CON TORNILLOS FALTANTES") 1,75in y un código (B300019L) 0,68in.
    # Total 7,1in como el resto.
    parts_table = Table(parts_rows, colWidths=[2.2*inch, 1.95*inch, 1.95*inch, 1.0*inch], repeatRows=1)
    parts_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('BACKGROUND', (0, 0), (-1, 0), colors.lightgrey),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story.append(parts_table)
    story.append(Spacer(1, 0.15*inch))

    # OBSERVACIONES - texto libre que puede ser largo (varias oraciones);
    # _cell() lo envuelve en líneas en vez de desbordar hacia afuera de la
    # tabla en una sola línea gigante. #332: lo cargado en la ficha o la
    # celda vacía - antes ponía un texto de relleno ("Ingreso reciente,
    # pendiente inspección inicial") que el cliente no quiere ver.
    story.append(Paragraph("OBSERVACIONES", heading_style))
    obs_data = [[_cell(ficha['observaciones'] or "", cell_style)]]
    obs_table = Table(obs_data, colWidths=[7.1*inch])
    obs_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('MINHEIGHT', (0, 0), (-1, -1), 0.5*inch),
    ]))
    story.append(obs_table)
    story.append(Spacer(1, 0.15*inch))

    # DIAGNÓSTICO DE REPARACIÓN - mismo motivo que OBSERVACIONES.
    story.append(Paragraph("DIAGNÓSTICO DE REPARACIÓN", heading_style))
    rep_diag_data = [[_cell(ficha['diagnostico_reparacion'] or "", cell_style)]]  # #332: sin relleno
    rep_diag_table = Table(rep_diag_data, colWidths=[7.1*inch])
    rep_diag_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('MINHEIGHT', (0, 0), (-1, -1), 0.5*inch),
    ]))
    story.append(rep_diag_table)
    story.append(Spacer(1, 0.15*inch))

    # CICLOS Y DATOS FINALES
    story.append(Paragraph("CICLOS Y DATOS FINALES", heading_style))
    marca_rows = [
        [_cell("N° DE CICLOS DE LA MÁQUINA CON LAS QUE SALE DE ST", cell_style_bold), _cell(ficha['n_ciclos'] or 0, cell_style)],
        [_cell("HORAS ADICIONALES DE TRABAJO", cell_style_bold), _cell(ficha['horas_adic'] or "NO APLICA", cell_style)],
        [_cell("MECANIZADO ADICIONAL REALIZADO A LA MAQUINA", cell_style_bold), _cell(ficha['mecanizado_adic'] or "NO APLICA", cell_style)],
        # #331
        [_cell("MANO DE OBRA", cell_style_bold), _cell((ficha['mano_de_obra'] or "NO APLICA").upper(), cell_style)],
        [_cell("TIPO DE TRABAJO REALIZADO", cell_style_bold), _cell(raypac['tipo_solicitud'] if raypac else "", cell_style)],
        [_cell("TÉCNICO RESPONSABLE DEL ST DE DML", cell_style_bold), _cell(ficha['tecnico_resp'] or "", cell_style)],
    ]
    if not es_otra:  # #340
        marca_rows.insert(1, [_cell("TIPO DE MÁQUINA QUE INGRESO AL ST", cell_style_bold),
                              _cell(raypac['tipo_maquina'] if raypac else "A BATERIA", cell_style)])

    # #331: antes 5.8/1.3 - la mano de obra más larga ("MÓDULO REPARACIÓN
    # BASE (3 HS) - MÁQUINA BATERÍA O NEUMÁTICA", ~3.9in a 8.5pt) quedaba en
    # 4-5 renglones. El rótulo más largo ("N° DE CICLOS DE LA MÁQUINA CON
    # LAS QUE SALE DE ST", ~3.4in) sigue entrando en uno. Mismo ancho total.
    marca_table = Table(marca_rows, colWidths=[3.6*inch, 3.5*inch])
    marca_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('BACKGROUND', (0, 0), (-1, -1), colors.white),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(marca_table)

    # REPUESTOS COLOCADOS - arranca a continuación de lo anterior (antes iba
    # siempre en hoja nueva con PageBreak, dejando media hoja en blanco). El
    # CondPageBreak evita que el título quede solo al pie de una hoja.
    story.append(Spacer(1, 0.15*inch))
    story.append(CondPageBreak(1*inch))
    story.append(Paragraph("REPUESTOS COLOCADOS", heading_style))

    if repuestos:
        # #332: solo cantidad, código y descripción, todo en mayúscula. Se
        # sacan estado / en stock / en falta ("al cliente no le interesa").
        rep_rows = [["CANTIDAD", "CÓDIGO", "DESCRIPCIÓN"]]
        for rep in repuestos:
            rep_rows.append([
                str(rep['cantidad_utilizada'] or 1),
                # Descripción completa, sin cortar: _cell() hace wrap y la fila
                # crece lo que haga falta en vez de pisar la de abajo.
                _cell((rep['codigo_repuesto'] or "").upper(), rep_cell_style),
                _cell((rep['descripcion'] or "").upper(), rep_desc_style),
            ])

        rep_table = Table(rep_rows, colWidths=[1.0*inch, 1.6*inch, 4.5*inch],
                          repeatRows=1)  # repite el encabezado si la tabla sigue en otra hoja
        rep_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#808080')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 8.5),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(rep_table)
    else:
        story.append(Paragraph("No se registraron repuestos en esta ficha.",
                                ParagraphStyle('Italic', parent=normal_style, fontName='Helvetica-Oblique')))

    story.append(Spacer(1, 0.15*inch))

    # Generar PDF
    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def generar_pdf_pedido(pedido_id: int) -> bytes:
    """#374: hoja para preparar un pedido de repuestos de RAYPAC en el depósito
    de DML: qué repuestos, cuántos hay que enviar y dónde están (ubicación
    física en el depósito de DML). Solo la descargan ADMIN y DML_REPUESTOS:
    RAYPAC no ve la ubicación del stock de DML (#308). None si no existe.
    """
    db = get_db()
    pedido = db.execute("""
        SELECT p.*, u.nombre AS creado_por_nombre
        FROM pedidos_repuestos p
        LEFT JOIN users u ON u.id = p.creado_por
        WHERE p.id = %s
    """, (pedido_id,)).fetchone()
    if not pedido:
        return None
    detalles = db.execute("""
        SELECT d.codigo_repuesto, d.cantidad, COALESCE(m.item, '') AS item,
               su.codigo_ubicacion_fisica
        FROM pedidos_repuestos_detalles d
        LEFT JOIN matriz_repuestos m ON m.codigo_repuesto = d.codigo_repuesto
        LEFT JOIN stock_ubicaciones su ON su.codigo_repuesto = d.codigo_repuesto AND su.ubicacion = 'DML'
        WHERE d.pedido_id = %s
        ORDER BY d.codigo_repuesto
    """, (pedido_id,)).fetchall()

    buffer = BytesIO()
    # Mismo margen de 1,5 cm que la ficha (#263)
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=1.5*cm, bottomMargin=1.5*cm,
                            leftMargin=1.5*cm, rightMargin=1.5*cm)
    styles = getSampleStyleSheet()
    heading_style = ParagraphStyle('HeadingBox', parent=styles['Heading2'], fontSize=11,
                                   textColor=colors.darkblue, spaceAfter=3, fontName='Helvetica-Bold')
    small_style = ParagraphStyle('Small', parent=styles['Normal'], fontSize=8)
    cell_style = ParagraphStyle('Cell', parent=styles['Normal'], fontSize=8.5, leading=10)
    cell_style_bold = ParagraphStyle('CellBold', parent=cell_style, fontName='Helvetica-Bold')
    rep_cell_style = ParagraphStyle('RepCell', parent=styles['Normal'], fontSize=8, leading=9.5, alignment=TA_CENTER)
    rep_desc_style = ParagraphStyle('RepDesc', parent=rep_cell_style, alignment=0)
    empresa_style = ParagraphStyle('Empresa', parent=styles['Normal'], fontSize=14, leading=17,
                                   fontName='Helvetica-Bold')

    story = [_fila_empresa(empresa_style), Spacer(1, 0.08*inch)]

    # Encabezado: N° Pedido | número | PEDIDO DE REPUESTOS (mismo esquema que la ficha)
    header_table = Table([[
        Paragraph("<b>N° Pedido</b>", small_style),
        Paragraph(f"<b>{pedido['id']:07d}</b>", small_style),
        Paragraph("<b>PEDIDO DE REPUESTOS DE RAYPAC</b>", ParagraphStyle('Centered', parent=small_style, alignment=1)),
    ]], colWidths=[1.4*inch, 1.4*inch, 4.3*inch])
    header_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story += [header_table, Spacer(1, 0.15*inch)]

    info_rows = [
        [_cell("Fecha del pedido:", cell_style_bold), _cell(fecha_ddmmaaaa(pedido['created_at']), cell_style)],
        [_cell("Pidió:", cell_style_bold), _cell(pedido['creado_por_nombre'] or "", cell_style)],
    ]
    if pedido['observaciones']:
        info_rows.append([_cell("Observaciones:", cell_style_bold), _cell(pedido['observaciones'], cell_style)])
    info_table = Table(info_rows, colWidths=[2.2*inch, 4.9*inch])
    info_table.setStyle(TableStyle([
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    story += [info_table, Spacer(1, 0.15*inch)]

    # Anchos medidos con stringWidth() contra el peor caso real de la base
    # (2026-11-23, Helvetica 8pt): código ~1.0in, descripción ~2.34in,
    # ubicación ~0.85in. Igual van con _cell() por si aparece uno más largo.
    story.append(Paragraph("REPUESTOS A ENVIAR", heading_style))
    rep_rows = [["CÓDIGO", "DESCRIPCIÓN", "CANTIDAD", "UBICACIÓN"]]
    for d in detalles:
        rep_rows.append([
            _cell((d['codigo_repuesto'] or "").upper(), rep_cell_style),
            _cell((d['item'] or "").upper(), rep_desc_style),
            _cell(d['cantidad'], rep_cell_style),
            _cell(d['codigo_ubicacion_fisica'] or SIN_UBICACION, rep_cell_style),
        ])
    rep_table = Table(rep_rows, colWidths=[1.5*inch, 3.6*inch, 0.9*inch, 1.1*inch],
                      repeatRows=1)  # repite el encabezado si la tabla sigue en otra hoja
    rep_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#808080')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 8.5),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    story.append(rep_table)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# #429: manual de uso en PDF, uno por usuario
# ---------------------------------------------------------------------------

# Cómo se llama cada usuario en el PDF y en el nombre del archivo
NOMBRE_ROL_MANUAL = {
    "RAYPAC": ("RAYPAC", "RAYPAC"),
    "DML_ST": ("Técnico de DML", "TECNICO"),
    "DML_REPUESTOS": ("Repuestos de DML", "REPUESTOS"),
    "ADMIN": ("ADMIN (manual completo)", "ADMIN"),
}

_ITEM_LISTA = re.compile(r"^(\s*)(-|\d+\.)\s+(.*)$")
# Ancho útil de la hoja carta con márgenes de 1,5 cm (8,5in - 2 x 1,5cm ≈ 7,32in)
_ANCHO_MANUAL = 7.3 * inch


def _md_inline(texto):
    """Texto de un renglón del manual a marcado de reportlab: escapa <, > y &,
    pasa **negrita** a <b> y dibuja la flecha → con la fuente Symbol (Helvetica
    no la trae y saldría un cuadradito)."""
    t = xml_escape(texto)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return t.replace("→", '<font name="Symbol">→</font>')


def _md_tabla(filas, cell_style, head_style):
    """Una tabla Markdown (| a | b |) a una Table de reportlab. El ancho de
    cada columna va según lo largo de su texto, con un mínimo para que las
    columnas cortas no queden apretadas."""
    celdas = [[c.strip() for c in f.strip().strip("|").split("|")] for f in filas]
    celdas = [f for f in celdas if not all(re.fullmatch(r":?-{3,}:?", c) for c in f)]  # sin el | --- |
    n = max(len(f) for f in celdas)
    celdas = [f + [""] * (n - len(f)) for f in celdas]
    pesos = [min(max(max(len(f[i]) for f in celdas), 12), 60) for i in range(n)]
    anchos = [_ANCHO_MANUAL * p / sum(pesos) for p in pesos]
    datos = [[Paragraph(_md_inline(c), head_style if r == 0 else cell_style) for c in f]
             for r, f in enumerate(celdas)]
    tabla = Table(datos, colWidths=anchos, repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1f3a5f')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f2f5f9')]),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#9aa7b8')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    return tabla


def generar_pdf_manual(rol):
    """El manual de uso de `rol` en PDF, armado en el momento a partir de
    docs/MANUAL_DE_USO.md (services/manual.py filtra lo que ve cada usuario).
    Entiende lo que usa el manual: títulos #, ## y ###, párrafos, listas con
    - y 1. (con un nivel de sangría), tablas y **negrita**."""
    nombre_rol = NOMBRE_ROL_MANUAL[rol][0]
    lineas = manual_de(rol).splitlines()

    styles = getSampleStyleSheet()
    azul = colors.HexColor('#1f3a5f')
    normal = ParagraphStyle('ManNormal', parent=styles['Normal'], fontSize=10, leading=13.5, spaceAfter=5)
    h2 = ParagraphStyle('ManH2', parent=styles['Heading2'], fontSize=15, leading=19, textColor=azul,
                        spaceBefore=12, spaceAfter=6, keepWithNext=1)
    h3 = ParagraphStyle('ManH3', parent=styles['Heading3'], fontSize=12, leading=15, textColor=azul,
                        spaceBefore=8, spaceAfter=4, keepWithNext=1)
    item = ParagraphStyle('ManItem', parent=normal, leftIndent=16, bulletIndent=4, spaceAfter=3)
    subitem = ParagraphStyle('ManSubItem', parent=item, leftIndent=32, bulletIndent=20)
    cell = ParagraphStyle('ManCell', parent=styles['Normal'], fontSize=9, leading=11.5)
    head = ParagraphStyle('ManHead', parent=cell, fontName='Helvetica-Bold', textColor=colors.white)
    empresa_style = ParagraphStyle('ManEmpresa', parent=styles['Normal'], fontSize=14, leading=17,
                                   fontName='Helvetica-Bold')
    titulo_style = ParagraphStyle('ManTitulo', parent=styles['Title'], fontSize=22, leading=26,
                                  textColor=azul, spaceBefore=10, spaceAfter=2)
    sub_style = ParagraphStyle('ManSub', parent=styles['Normal'], fontSize=12, leading=15,
                               alignment=TA_CENTER, textColor=colors.HexColor('#555555'), spaceAfter=10)

    story = [_fila_empresa(empresa_style),
             Paragraph("MANUAL DE USO", titulo_style),
             Paragraph(f"Usuario: <b>{xml_escape(nombre_rol)}</b>", sub_style)]

    parrafo = []
    en_lista = False

    def cerrar_parrafo():
        if parrafo:
            story.append(Paragraph(_md_inline(" ".join(parrafo)), normal))
            parrafo.clear()

    i = 0
    while i < len(lineas):
        linea = lineas[i]
        texto = linea.strip()
        m = _ITEM_LISTA.match(linea)
        if en_lista and not m:
            story.append(Spacer(1, 4))  # aire entre el final de una lista y lo que sigue
            en_lista = False
        if not texto:
            cerrar_parrafo()
        elif texto.startswith("# "):
            cerrar_parrafo()  # el título del .md ya va arriba como "MANUAL DE USO"
        elif texto.startswith("## "):
            cerrar_parrafo()
            story.append(CondPageBreak(1.5 * inch))  # que un título no quede solo al pie de la hoja
            story.append(Paragraph(_md_inline(texto[3:]), h2))
        elif texto.startswith("### "):
            cerrar_parrafo()
            story.append(CondPageBreak(1.0 * inch))
            story.append(Paragraph(_md_inline(texto[4:]), h3))
        elif texto.startswith("|"):
            cerrar_parrafo()
            filas = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                filas.append(lineas[i])
                i += 1
            story += [_md_tabla(filas, cell, head), Spacer(1, 8)]
            continue
        elif m:
            cerrar_parrafo()
            en_lista = True
            sangria, marca, contenido = m.groups()
            vineta = "•" if marca == "-" else marca
            if sangria:
                vineta = "–" if marca == "-" else marca
            story.append(Paragraph(_md_inline(contenido), subitem if sangria else item, bulletText=vineta))
        else:
            parrafo.append(texto)
        i += 1
    cerrar_parrafo()

    def pie(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor('#777777'))
        canvas.drawString(1.5 * cm, 1 * cm, f"Manual de uso - {nombre_rol}")
        canvas.drawRightString(letter[0] - 1.5 * cm, 1 * cm, f"Página {doc.page}")
        canvas.restoreState()

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, topMargin=1.5*cm, bottomMargin=1.7*cm,
                            leftMargin=1.5*cm, rightMargin=1.5*cm,
                            title=f"Manual de uso - {nombre_rol}", author="DML Electricidad Industrial")
    doc.build(story, onFirstPage=pie, onLaterPages=pie)
    return buffer.getvalue()
