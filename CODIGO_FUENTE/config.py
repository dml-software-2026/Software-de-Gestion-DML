import os
import sys

# Detectar si es ejecutable compilado
IS_EXECUTABLE = getattr(sys, 'frozen', False)
if IS_EXECUTABLE:
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


DEFAULT_SECRET_KEY = "dev-secret-change-me"


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", DEFAULT_SECRET_KEY)
    DATABASE = os.path.join(BASE_DIR, "dml.db")
    DATABASE_URL = os.getenv("DATABASE_URL")
    RESEND_API_KEY = os.getenv("RESEND_API_KEY")
    MAIL_FROM = os.getenv("MAIL_FROM", "onboarding@resend.dev")
    MAIL_DEV_REDIRECT = os.getenv("MAIL_DEV_REDIRECT")
    # #311: clave que manda el workflow de GitHub para pedir el backup semanal.
    # Sin esta variable, /admin/backup/auto no hace nada.
    BACKUP_AUTO_TOKEN = os.getenv("BACKUP_AUTO_TOKEN")
    # #379: la cookie de sesión no viaja en formularios que vienen de otros
    # sitios (Lax) y, en Render (siempre HTTPS), solo viaja por HTTPS. En
    # local es http, por eso Secure va solo con la variable RENDER.
    SESSION_COOKIE_SAMESITE = "Lax"
    # #380: el token CSRF dura lo que la sesión. Por defecto vencía a la hora:
    # una ficha abierta más de una hora sin guardar fallaba al guardar.
    WTF_CSRF_TIME_LIMIT = None
    SESSION_COOKIE_SECURE = bool(os.getenv("RENDER"))


def validar_secret_key(secret_key, en_render):
    """#376: en Render la app no arranca sin una SECRET_KEY propia.

    SECRET_KEY firma las cookies de sesión. El default de arriba está
    publicado en el repo (público): con él, cualquiera puede armarse una
    sesión de ADMIN sin contraseña. Pasó en prod y dev hasta el 2026-11-23.
    Render define sola la variable RENDER; en local se sigue permitiendo
    el default para no complicar el setup."""
    if en_render and (not secret_key or secret_key == DEFAULT_SECRET_KEY):
        raise RuntimeError(
            "Falta la variable de entorno SECRET_KEY (o tiene el valor por "
            "defecto). Cargarla en Render: Environment -> Add variable -> "
            "SECRET_KEY -> Generate."
        )


# #375: largo mínimo de una contraseña (alta/edición de usuarios y "Cambiar mi contraseña")
PASSWORD_MIN = 6

# Los técnicos (#412, antes TECNICOS_ST) y las opciones de mano de obra
# (#414, antes MANO_DE_OBRA_OPCIONES) ya no están acá: se manejan desde
# Admin → Listas (services/opciones.py).

# #409: partes del "Estado del equipo", en el orden de la ficha modelo del
# cliente. ÚNICA fuente de la lista: el alta del ticket, la creación y edición
# de la ficha, la vista y el PDF salen de acá. (nombre que se ve, columna de
# la tabla tickets). Para sumar una parte: agregarla acá (la columna nueva de
# tickets la crea migrate_db sola). OTROS es texto libre (#330) y va última.
PARTES_EQUIPO = [
    ("ESTADO DEL EQUIPO", "estado_equipo"),
    ("CARCAZA NARANJA", "carcaza"),
    ("BASE NEGRA", "base_negra"),
    ("TAPA RUEDA ARRASTRE", "cubre_feedwheel"),
    ("BASE METÁLICA", "base_metalica"),
    ("MANGO", "mango"),
    ("BOTONES", "botones"),
    ("PORTA BATERÍA", "porta_bateria"),
    ("BATERÍA", "bateria"),
    ("COVER", "cover"),
    ("WEAR PLATE", "wear_plate"),
    ("PLAQUETA BASE", "plaqueta_base"),
    ("PLACA DIGITAL CARCAZA", "placa_digital_carcaza"),
    ("MOTOR DE ARRASTRE", "motor_arrastre"),
    ("MOTOR DE SOLDADO", "motor_sellado"),
    ("CUCHILLA", "cuchilla"),
    ("PLATINA DE SOLDADO ARRIBA", "platina_soldado_arriba"),
    ("PLATINA DE SOLDADO ABAJO", "platina_soldado_abajo"),
    ("PLATINA DE RUEDA DE ARRASTRE", "platina_rueda_arrastre"),
    ("RUEDA DE ARRASTRE", "rueda_arrastre"),
    ("SERVO", "servo"),
    ("RESORTE", "resorte_manija"),
    ("TORNILLOS", "tornillos"),
    ("OTROS", "otros"),
]
PARTE_OTROS = "OTROS"

# #409: nombres de antes -> nombre nuevo (misma parte, misma columna). Las
# fichas cerradas o ya enviadas conservan el nombre viejo; las que seguían en
# reparación se renombraron en la migración.
PARTES_NOMBRES_VIEJOS = {
    "CARCAZA": "CARCAZA NARANJA",
    "CUBRE FEEDWHEEL": "TAPA RUEDA ARRASTRE",
    "MOTOR DE SELLADO": "MOTOR DE SOLDADO",
    "RESORTE DE MANIJA": "RESORTE",
}

# #409: estados que se pueden elegir para cada parte (los mismos para todas,
# confirmado por el cliente). "POR INSPECCIONAR" = todavía sin revisar.
OPCIONES_ESTADO_PARTE = [
    "BUENO", "OK", "A PROBAR", "ROTO", "CON TORNILLOS FALTANTES", "FALTANTE", "DESGASTADA", "NO APLICA",
]
PARTE_SIN_REVISAR = "POR INSPECCIONAR"

# #431: cada repuesto de la ficha va a una parte (dml_repuestos.parte guarda el
# nombre de la parte) o a "Otros", que no es ninguna parte y no se muestra en
# la tabla de partes. Los repuestos de antes del #431 tienen parte NULL.
REPUESTO_SIN_PARTE = "SIN PARTE"
