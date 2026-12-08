from CODIGO_FUENTE.extensions import get_db

SIN_NUMERO = "Sin asignar"


def formato_ficha(numero):
    """#407: N° de ficha con 7 dígitos ("0000883"), o "Sin asignar" si la
    ficha todavía no se envió a RAYPAC. Filtro de Jinja: {{ n|nficha }}."""
    return f"{numero:07d}" if numero is not None else SIN_NUMERO


def generate_ficha_number():
    """Genera el próximo número de ficha correlativo.

    #407: se llama al enviar la ficha a RAYPAC ("lista para retirar"), no al
    crearla. Toma un lock de la transacción para que dos fichas enviadas a la
    vez no saquen el mismo número; se libera solo con el commit/rollback.
    """
    db = get_db()
    db.execute("SELECT pg_advisory_xact_lock(407)")
    last = db.execute("SELECT MAX(numero_ficha) as max FROM dml_fichas").fetchone()
    return (last['max'] or 500) + 1


def generate_ticket_number(serial):
    """Genera número de ticket basado en número de serie: TK-{serie}.

    #259: una misma máquina puede entrar a DML varias veces, y numero_ticket
    es UNIQUE (en tickets y en dml_fichas). La primera vez queda TK-{serie}
    como siempre; las siguientes, TK-{serie}-2, TK-{serie}-3, etc.
    """
    db = get_db()
    base = f"TK-{serial.strip().upper()}"
    numero, n = base, 1
    while db.execute(
        """SELECT 1 FROM tickets WHERE numero_ticket = %s
           UNION ALL SELECT 1 FROM dml_fichas WHERE numero_ticket = %s""",
        (numero, numero),
    ).fetchone():
        n += 1
        numero = f"{base}-{n}"
    return numero
