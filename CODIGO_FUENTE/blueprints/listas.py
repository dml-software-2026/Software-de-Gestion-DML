# CODIGO_FUENTE/blueprints/listas.py
"""Admin → Listas (#400, issue padre #411): ADMIN maneja las listas de la app
(por ahora, los comerciales de RAYPAC) sin cambiar el código.

Las opciones no se borran, se desactivan: los registros viejos guardan el
texto, así que se siguen viendo igual. Ver services/opciones.py.
"""
import re

from flask import Blueprint, flash, redirect, render_template, request, url_for
from psycopg2.errors import UniqueViolation

from CODIGO_FUENTE.decorators import get_current_user, log_action, login_required, role_required
from CODIGO_FUENTE.extensions import get_db
from CODIGO_FUENTE.services.opciones import LISTAS, opciones_de

listas_bp = Blueprint("listas", __name__, url_prefix="/admin/listas")

VALOR_MAX = 100
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _volver(lista):
    return redirect(url_for("listas.listas", _anchor=f"lista-{lista}"))


def _limpiar(texto):
    """Sin espacios de más (adelante, atrás ni repetidos en el medio)."""
    return " ".join((texto or "").split())


def _normalizar_valor(config, valor):
    """El valor sin espacios de más; en mayúscula si la lista lo pide (#413)."""
    valor = _limpiar(valor)
    return valor.upper() if config.get("mayusculas") else valor


def _normalizar_extra(config, extra):
    """El dato extra sin espacios de más; los mails, en minúscula."""
    extra = _limpiar(extra) or None
    if extra and config.get("extra_tipo") == "email":
        extra = extra.lower()
    return extra


def _validar(config, valor, extra):
    """Mensaje de error, o None si está todo bien."""
    if not valor:
        return f"El campo {config['valor']} es obligatorio."
    if len(valor) > VALOR_MAX:
        return f"{config['valor']} no puede tener más de {VALOR_MAX} caracteres."
    for reservado in config.get("reservados", ()):
        if valor.upper() == reservado or valor.upper().startswith(reservado + ":"):
            return f"«{reservado}» es una opción fija del sistema: no se puede cargar en esta lista."
    if config["extra"]:
        if config.get("extra_obligatorio") and not extra:
            return f"El campo {config['extra']} es obligatorio."
        if extra and config.get("extra_tipo") == "email" and not EMAIL_RE.match(extra):
            return f"«{extra}» no es un mail válido."
    return None


def _extra_repetido(db, lista, config, extra, id=None):
    """Mensaje si otra opción de la lista ya tiene ese dato extra (ej. el mismo
    mail), contando las dadas de baja; None si no hay problema."""
    if not (extra and config.get("extra_unico")):
        return None
    otra = db.execute(
        """SELECT valor, activo FROM opciones
           WHERE lista = %s AND LOWER(extra) = LOWER(%s) AND id IS DISTINCT FROM %s""",
        (lista, extra, id),
    ).fetchone()
    if not otra:
        return None
    baja = "" if otra["activo"] else " (dado de baja)"
    return f"El {config['extra'].lower()} {extra} ya lo tiene «{otra['valor']}»{baja}."


def _opcion(db, id):
    """La opción (bloqueada para escribir), o None si no existe o su lista ya no está en LISTAS."""
    fila = db.execute("SELECT * FROM opciones WHERE id = %s FOR UPDATE", (id,)).fetchone()
    return fila if fila and fila["lista"] in LISTAS else None


@listas_bp.route("", methods=["GET"])
@login_required
@role_required("ADMIN")
def listas():
    secciones = [(clave, config, opciones_de(clave, incluir_inactivas=True)) for clave, config in LISTAS.items()]
    return render_template("listas.html", secciones=secciones, valor_max=VALOR_MAX)


@listas_bp.route("/<lista>/agregar", methods=["POST"])
@login_required
@role_required("ADMIN")
def agregar(lista):
    config = LISTAS.get(lista)
    if not config:
        flash("Esa lista no existe.", "error")
        return redirect(url_for("listas.listas"))

    valor = _normalizar_valor(config, request.form.get("valor"))
    extra = _normalizar_extra(config, request.form.get("extra"))
    db = get_db()
    error = _validar(config, valor, extra) or _extra_repetido(db, lista, config, extra)
    if error:
        flash(error, "error")
        return _volver(lista)

    fila = db.execute(
        """INSERT INTO opciones (lista, valor, extra, orden)
           VALUES (%s, %s, %s, (SELECT COALESCE(MAX(orden), 0) + 1 FROM opciones WHERE lista = %s))
           ON CONFLICT (lista, valor) DO NOTHING RETURNING id""",
        (lista, valor, extra, lista),
    ).fetchone()
    db.commit()

    if fila:
        log_action(get_current_user()["id"], "CREATE", "opciones", fila["id"], None, f"{lista}: {valor}")
        flash(f"«{valor}» agregado a {config['nombre']}.", "success")
    else:
        flash(f"«{valor}» ya está en {config['nombre']} (si está dado de baja, activalo).", "info")
    return _volver(lista)


@listas_bp.route("/opcion/<int:id>/editar", methods=["POST"])
@login_required
@role_required("ADMIN")
def editar(id):
    db = get_db()
    opcion = _opcion(db, id)
    if not opcion:
        db.rollback()
        flash("Esa opción no existe.", "error")
        return redirect(url_for("listas.listas"))

    config = LISTAS[opcion["lista"]]
    valor = _normalizar_valor(config, request.form.get("valor"))
    extra = _normalizar_extra(config, request.form.get("extra"))
    error = _validar(config, valor, extra) or _extra_repetido(db, opcion["lista"], config, extra, id)
    if error:
        db.rollback()
        flash(error, "error")
        return _volver(opcion["lista"])

    try:
        db.execute("UPDATE opciones SET valor = %s, extra = %s WHERE id = %s", (valor, extra, id))
        db.commit()
    except UniqueViolation:
        db.rollback()
        flash(f"Ya hay otra opción «{valor}» en {config['nombre']}.", "error")
        return _volver(opcion["lista"])

    log_action(get_current_user()["id"], "UPDATE", "opciones", id,
               f"{opcion['valor']} ({opcion['extra'] or ''})", f"{valor} ({extra or ''})")
    flash(f"«{valor}» actualizado. Los registros que ya lo tenían cargado no cambian.", "success")
    return _volver(opcion["lista"])


@listas_bp.route("/opcion/<int:id>/toggle", methods=["POST"])
@login_required
@role_required("ADMIN")
def toggle(id):
    db = get_db()
    opcion = _opcion(db, id)
    if not opcion:
        db.rollback()
        flash("Esa opción no existe.", "error")
        return redirect(url_for("listas.listas"))

    db.execute("UPDATE opciones SET activo = NOT activo WHERE id = %s", (id,))
    db.commit()
    activo = not opcion["activo"]
    log_action(get_current_user()["id"], "TOGGLE", "opciones", id, str(opcion["activo"]), str(activo))
    if activo:
        flash(f"«{opcion['valor']}» activado: vuelve a aparecer en el desplegable.", "success")
    else:
        flash(f"«{opcion['valor']}» dado de baja: ya no aparece en el desplegable "
              "(los registros que ya lo tenían cargado no cambian).", "success")
    return _volver(opcion["lista"])


@listas_bp.route("/opcion/<int:id>/mover", methods=["POST"])
@login_required
@role_required("ADMIN")
def mover(id):
    """Sube o baja una opción un lugar (el orden en que aparece en el desplegable)."""
    db = get_db()
    opcion = _opcion(db, id)
    if not opcion:
        db.rollback()
        flash("Esa opción no existe.", "error")
        return redirect(url_for("listas.listas"))

    ids = [f["id"] for f in db.execute(
        "SELECT id FROM opciones WHERE lista = %s ORDER BY orden, valor FOR UPDATE", (opcion["lista"],)
    ).fetchall()]
    i = ids.index(id)
    j = i - 1 if request.form.get("direccion") == "subir" else i + 1
    if 0 <= j < len(ids):
        ids[i], ids[j] = ids[j], ids[i]
        # Renumera toda la lista 1..n: así no quedan empates de orden.
        db.execute(
            "UPDATE opciones o SET orden = n.orden FROM unnest(%s::int[]) WITH ORDINALITY AS n(id, orden) WHERE o.id = n.id",
            (ids,),
        )
    db.commit()
    return _volver(opcion["lista"])
