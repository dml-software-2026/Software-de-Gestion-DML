"""Manual de uso por usuario (#428).

docs/MANUAL_DE_USO.md es la única fuente del manual. Tiene bloques marcados
con comentarios HTML, cada marca sola en su renglón:

    <!-- usuarios: RAYPAC, DML_ST -->
    ...lo ven solo RAYPAC y el técnico...
    <!-- /usuarios -->

Lo que no está dentro de ningún bloque lo ven todos. ADMIN ve todo.
manual_de(rol) devuelve el Markdown de ese usuario, sin las marcas ni el
comentario del principio que explica cómo está armado el archivo. Lo usa el
botón "Manual de uso" (#429) para armar el PDF de cada usuario.
"""
import os
import re

from CODIGO_FUENTE.config import BASE_DIR

MANUAL_PATH = os.path.join(BASE_DIR, "docs", "MANUAL_DE_USO.md")
ROLES = ("RAYPAC", "DML_ST", "DML_REPUESTOS", "ADMIN")

_INICIO = re.compile(r"^<!--\s*usuarios:\s*(.+?)\s*-->$")
_FIN = re.compile(r"^<!--\s*/usuarios\s*-->$")


class ManualMalArmado(ValueError):
    """Una marca de bloque sin cerrar, anidada o con un rol que no existe."""


def filtrar_manual(texto, rol):
    """El Markdown del manual con solo lo que ve `rol`."""
    lineas = texto.splitlines()
    # El comentario de arriba (cómo está armado el archivo) no va en el manual
    if lineas and lineas[0].startswith("# "):
        for i, linea in enumerate(lineas[1:], start=1):
            if linea.strip() == "<!--":
                fin = next((j for j in range(i + 1, len(lineas)) if lineas[j].strip() == "-->"), None)
                if fin is None:
                    raise ManualMalArmado("El comentario del principio no se cierra")
                lineas = lineas[:i] + lineas[fin + 1:]
                break
            if linea.strip():
                break

    salida = []
    roles_bloque = None  # None = fuera de bloque
    for n, linea in enumerate(lineas, start=1):
        inicio, fin = _INICIO.match(linea.strip()), _FIN.match(linea.strip())
        if inicio:
            if roles_bloque is not None:
                raise ManualMalArmado(f"Renglón {n}: bloque dentro de otro bloque")
            roles_bloque = {r.strip() for r in inicio.group(1).split(",")}
            desconocidos = roles_bloque - set(ROLES)
            if desconocidos:
                raise ManualMalArmado(f"Renglón {n}: roles que no existen: {sorted(desconocidos)}")
            continue
        if fin:
            if roles_bloque is None:
                raise ManualMalArmado(f"Renglón {n}: cierre de bloque sin abrir")
            roles_bloque = None
            continue
        if roles_bloque is None or rol == "ADMIN" or rol in roles_bloque:
            salida.append(linea)
    if roles_bloque is not None:
        raise ManualMalArmado("Hay un bloque que no se cierra")

    # Sin los renglones en blanco de más que dejan los bloques que no van
    return re.sub(r"\n{3,}", "\n\n", "\n".join(salida)).strip() + "\n"


def manual_de(rol):
    """El manual de un usuario, leído del archivo en el momento (así un
    cambio en el .md se ve en el próximo PDF sin reiniciar nada)."""
    if rol not in ROLES:
        raise ValueError(f"Rol desconocido: {rol}")
    with open(MANUAL_PATH, encoding="utf-8") as f:
        return filtrar_manual(f.read(), rol)
