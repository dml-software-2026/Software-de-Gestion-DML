"""
cargar_pagos.py

Segunda pasada de la carga histórica (#439): N° FACTURA, PAGO RAYPAC y
PAGO TECNICO de las fichas que ya están en la base, desde las planillas del
cliente. cargar_historico.py (#383) dejó estas columnas afuera a propósito.

Uso (desde la raíz del repo):
    python -m CODIGO_FUENTE.scripts.cargar_pagos PLANILLA.xlsx [MAQUINAS.xlsx ...] --dry-run
    python -m CODIGO_FUENTE.scripts.cargar_pagos PLANILLA.xlsx [MAQUINAS.xlsx ...]

Acepta varias planillas: si una ficha aparece en más de una, manda la
última. Así "Máquinas en DML" (que trae Pago Raypac y Pago técnico propios)
pisa lo que se dedujo de la planilla de reparación interna.

De dónde sale cada valor (criterio de David, 2026-12-18):
- PAGO RAYPAC: la planilla de reparación no lo tiene. "Las que tienen
  factura ya fueron pagadas": N° factura con número -> PAGADO; con
  SIN CARGO / SIN COSTO / SC / ... -> SIN COSTO; vacía -> DEBE.
  Si la planilla sí trae la columna "Pago Raypac", se usa esa.
- PAGO TECNICO: columna "Pago Ricardo" (o "Pago técnico").
- N° FACTURA: solo el número ("FACTURA 817" -> "817").
- "SIN CARGO" (o SIN COSTO) en Facturar -> Pago RAYPAC SIN COSTO y sin
  N° factura, aunque la fila esté dentro del bloque de una factura.
- "OK" (875-887) y "COSTO PRESUPUESTO" (681) -> PAGADO: "si tiene OK en
  Facturar es porque está paga; la factura la busca él a mano" (David).
- N° factura y Pago Ricardo son celdas combinadas que abarcan varias fichas:
  se leen con expandir_combinadas para que el valor llegue a todas.
Un valor que no está en VALORES_PAGO frena la carga (mejor que adivinar):
agregarlo ahí. VALORES_SIN_DEFINIR sirve para dejar uno sin cargar,
listado en el reporte, mientras se consulta.

Cuidados, para poder correrlo en prod:
- Solo actualiza fichas que ya existen y cuyo N° de serie coincide con el
  de la planilla. Si no coincide (ej. el número lo usa una ficha de prueba)
  no la toca y la informa como CHOQUE.
- No pisa lo que ya se cargó desde la app: si la base tiene un pago que no
  es DEBE, o un N° de factura distinto, lo deja y lo informa como CONFLICTO.
- Reejecutable: lo que ya está igual no se vuelve a escribir.

--dry-run hace todo dentro de una transacción y al final la deshace.
"""

import argparse
import csv
import os
import re
import sys
from datetime import datetime
from pathlib import Path

from CODIGO_FUENTE.scripts.cargar_historico import (
    _normalizar,
    _texto,
    get_connection,
    leer_planilla,
    parse_ficha,
)

DEBE = "DEBE"
PAGADO = "PAGADO"
SIN_COSTO = "SIN COSTO"
EN_GARANTIA = "EN GARANTÍA"

# Texto de la planilla (normalizado: sin tildes, minúsculas) -> opción
VALORES_PAGO = {
    "pagado": PAGADO,
    "sin cargo": SIN_COSTO,
    "sin costo": SIN_COSTO,
    "sc": SIN_COSTO,
    "s/cargo": SIN_COSTO,
    "sin costo de mano de obra": SIN_COSTO,
    "en garantia": EN_GARANTIA,
    "no": DEBE,
    "----": SIN_COSTO,   # "no corresponde" (588, máquina de RAYPAC sin cargo)
    "ok": PAGADO,
    "costo presupuesto": PAGADO,
}
# Valores en consulta con el cliente: no se cargan y salen en el reporte.
VALORES_SIN_DEFINIR = set()
# En la columna N° factura, textos que no son un número ni un pago
FACTURA_VACIA = {"no aplica"}

FACTURA_RE = re.compile(r"^\s*factura\s*n?[°º]?\s*(.+?)\s*$", re.IGNORECASE)

SIN_DEFINIR = object()  # marca para "hay dato pero no sabemos qué significa"


# ----------------------------------------------------------------- parseo

def parse_pago(valor):
    """Valor de una columna de pago -> opción, None si está vacía, o SIN_DEFINIR."""
    texto = _texto(valor)
    if texto is None:
        return None
    norm = _normalizar(texto)
    if norm in VALORES_SIN_DEFINIR:
        return SIN_DEFINIR
    if norm in VALORES_PAGO:
        return VALORES_PAGO[norm]
    raise ValueError(f"valor de pago desconocido: {texto!r}")


def parse_factura(valor):
    """Columna N° factura -> (numero_factura, pago_raypac deducido).

    'FACTURA 817' -> ('817', PAGADO); 'SIN CARGO' -> (None, SIN COSTO);
    vacía -> (None, None); 'OK' -> (None, PAGADO).
    """
    texto = _texto(valor)
    if texto is None or _normalizar(texto) in FACTURA_VACIA:
        return None, None
    m = FACTURA_RE.match(texto)
    if m:
        return " ".join(m.group(1).split()), PAGADO
    if isinstance(valor, (int, float)) or texto.replace("-", "").replace(" ", "").isdigit():
        return texto, PAGADO
    return None, parse_pago(texto)


def _serie(valor):
    texto = _texto(valor)
    if texto is None:
        return None
    if isinstance(valor, float) and valor.is_integer():
        texto = str(int(valor))
    return texto.upper()


def es_sin_cargo(valor):
    """Columna Facturar: 'SIN CARGO', 'OK SIN CARGO', 'SIN COSTO...', 'SC'."""
    texto = _texto(valor)
    if texto is None:
        return False
    norm = _normalizar(texto)
    return "sin cargo" in norm or "sin costo" in norm or norm in ("sc", "s/cargo")


def armar_pago(fila):
    """Fila de planilla -> (ficha_n, serie, {campo: valor}, [avisos]).

    El dict solo trae los campos con un valor que se puede cargar. Si la
    fila no tiene un N° de ficha numérico devuelve ficha_n None.
    """
    ficha_n, _ = parse_ficha(fila.get("ficha_n"))
    avisos = []
    if ficha_n is None:
        return None, None, {}, avisos

    datos = {}
    numero, raypac = parse_factura(fila.get("n_factura"))
    if es_sin_cargo(fila.get("facturar")):
        # 568, 812, 817: "SIN CARGO" en Facturar pero dentro del bloque
        # combinado de una factura del lote. La factura no las cobró (Ivo,
        # 2026-12-18): SIN COSTO y sin N° factura. Pago Ricardo, como diga.
        numero, raypac = None, SIN_COSTO
    if numero:
        datos["numero_factura"] = numero
    if "pago_raypac" in fila and fila.get("pago_raypac") is not None:
        raypac = parse_pago(fila.get("pago_raypac"))
    tecnico = parse_pago(fila.get("pago_tecnico"))

    for campo, valor, columna in (("pago_raypac", raypac, "n_factura"),
                                  ("pago_tecnico", tecnico, "pago_tecnico")):
        if valor is SIN_DEFINIR:
            origen = fila.get("pago_raypac") if campo == "pago_raypac" and fila.get("pago_raypac") is not None \
                else fila.get(columna)
            avisos.append(f"{campo}: '{_texto(origen)}' sin definir, no se carga")
        elif valor is not None:
            datos[campo] = valor
    return ficha_n, _serie(fila.get("serie")), datos, avisos


def leer_pagos(paths):
    """Lee las planillas en orden. Si una ficha está en más de una, la
    última pisa solo los campos que trae completos (en "Máquinas en DML" la
    887 tiene las columnas de pago vacías: queda lo de la otra planilla).
    Devuelve {ficha_n: (fila_planilla, archivo, serie, datos, avisos)}."""
    pagos = {}
    for path in paths:
        for fila in leer_planilla(path, expandir_combinadas=True):
            ficha_n, serie, datos, avisos = armar_pago(fila)
            if ficha_n is None:
                continue
            if ficha_n in pagos:
                _, archivo_ant, serie_ant, datos_ant, avisos_ant = pagos[ficha_n]
                if Path(path).name == archivo_ant:
                    avisos = avisos + ["N° de ficha repetido en la planilla: manda la última fila"]
                # Los avisos de un campo que ahora sí tiene valor ya no corren
                avisos = [a for a in avisos_ant if a.split(":")[0] not in datos] + avisos
                datos = {**datos_ant, **datos}
                serie = serie or serie_ant
            pagos[ficha_n] = (fila["_fila"], Path(path).name, serie, datos, avisos)
    return pagos


# ----------------------------------------------------------------- base

def ficha_en_base(cur, numero):
    cur.execute("""
        SELECT f.id, f.numero_factura, f.pago_raypac, f.pago_tecnico, r.numero_serie
        FROM dml_fichas f LEFT JOIN raypac_entries r ON r.id = f.raypac_id
        WHERE f.numero_ficha = %s
    """, (numero,))
    return cur.fetchall()


def cambios_a_aplicar(actual, datos):
    """Compara la ficha de la base con lo de la planilla.
    Devuelve ({campo: valor nuevo}, [conflictos])."""
    cambios, conflictos = {}, []
    for campo, nuevo in datos.items():
        viejo = actual[campo]
        if viejo == nuevo:
            continue
        sin_tocar = viejo in (None, "") if campo == "numero_factura" else viejo == DEBE
        if sin_tocar:
            cambios[campo] = nuevo
        else:
            conflictos.append(f"{campo}: la base tiene '{viejo}', la planilla dice '{nuevo}' (se deja el de la base)")
    return cambios, conflictos


def parse_args():
    parser = argparse.ArgumentParser(description="Carga N° factura y pagos de las fichas desde las planillas del cliente (#439).")
    parser.add_argument("planillas", nargs="+", help=".xlsx/.csv del cliente; si una ficha está en varias, manda la última")
    parser.add_argument("--dry-run", action="store_true", help="mostrar qué haría sin escribir nada")
    return parser.parse_args()


def main():
    from psycopg2.extras import RealDictCursor

    args = parse_args()
    for path in args.planillas:
        if not os.path.isfile(path):
            print(f"ERROR: no se encontró el archivo '{path}'", file=sys.stderr)
            sys.exit(1)

    try:
        pagos = leer_pagos(args.planillas)
    except ValueError as e:
        print(f"ERROR: {e}. Agregarlo a VALORES_PAGO o VALORES_SIN_DEFINIR antes de cargar.", file=sys.stderr)
        sys.exit(1)
    print(f"[INFO] {len(pagos)} fichas leídas de {len(args.planillas)} planilla(s)")

    conn = get_connection()
    actualizadas, iguales, no_estan, choques, conflictos, sin_definir = [], [], [], [], [], []
    reporte = []

    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        cur.execute("SELECT current_database() AS db, current_user AS usr")
        info = cur.fetchone()
        print(f"[INFO] Base: '{info['db']}' como '{info['usr']}'" + ("  (DRY-RUN: no se guarda nada)" if args.dry_run else ""))

        for ficha_n in sorted(pagos):
            fila_n, archivo, serie, datos, avisos = pagos[ficha_n]
            donde = f"{archivo}:{fila_n}"
            for aviso in avisos:
                reporte.append((donde, ficha_n, "SIN DEFINIR" if "sin definir" in aviso else "AVISO", aviso))
            if any("sin definir" in a for a in avisos):
                sin_definir.append(ficha_n)

            filas = ficha_en_base(cur, ficha_n)
            if not filas:
                no_estan.append(ficha_n)
                reporte.append((donde, ficha_n, "NO ESTÁ", "la ficha no está en la base"))
                continue
            if len(filas) > 1:
                choques.append(ficha_n)
                reporte.append((donde, ficha_n, "CHOQUE", f"hay {len(filas)} fichas con ese número"))
                continue
            actual = filas[0]
            if serie and (actual["numero_serie"] or "").strip().upper() != serie:
                choques.append(ficha_n)
                reporte.append((donde, ficha_n, "CHOQUE",
                                f"serie distinta: base '{actual['numero_serie']}', planilla '{serie}'"))
                continue

            cambios, conf = cambios_a_aplicar(actual, datos)
            for c in conf:
                reporte.append((donde, ficha_n, "CONFLICTO", c))
            if conf:
                conflictos.append(ficha_n)
            if not cambios:
                iguales.append(ficha_n)
                continue

            columnas = ", ".join(f"{campo} = %s" for campo in cambios)
            cur.execute(f"UPDATE dml_fichas SET {columnas}, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                        (*cambios.values(), actual["id"]))
            actualizadas.append(ficha_n)
            reporte.append((donde, ficha_n, "ACTUALIZADA",
                            "; ".join(f"{campo} = {valor}" for campo, valor in cambios.items())))

        if args.dry_run:
            conn.rollback()
        else:
            conn.commit()
    finally:
        conn.close()

    print(f"\n[RESUMEN] {'(DRY-RUN) ' if args.dry_run else ''}"
          f"{len(actualizadas)} actualizadas, {len(iguales)} sin cambios, "
          f"{len(no_estan)} no están en la base, {len(choques)} choques, "
          f"{len(conflictos)} con conflictos, {len(sin_definir)} con valores sin definir")
    if choques:
        print(f"[ATENCIÓN] Choques (no se tocaron): {choques}")
    if conflictos:
        print(f"[ATENCIÓN] Conflictos con lo cargado en la app: {conflictos}")
    if sin_definir:
        print(f"[ATENCIÓN] Valores sin definir (no se cargaron): {sin_definir}")
    if no_estan:
        print(f"[INFO] No están en la base: {no_estan}")

    if reporte:
        # Junto a la primera planilla (fuera del repo): tiene datos del cliente.
        destino = Path(args.planillas[0]).resolve().parent / f"reporte_pagos_{datetime.now():%Y-%m-%d-%H%M}.csv"
        with open(destino, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["planilla:fila", "ficha", "resultado", "detalle"])
            w.writerows(reporte)
        print(f"[INFO] Detalle por ficha en: {destino}")


if __name__ == "__main__":
    main()
