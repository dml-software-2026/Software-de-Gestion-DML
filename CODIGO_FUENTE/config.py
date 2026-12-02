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
