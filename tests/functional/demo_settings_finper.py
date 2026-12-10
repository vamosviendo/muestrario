"""Settings para levantar finper en local durante tests funcionales."""
import sys
import types
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[2]
FINPER_SRC = RAIZ / "src" / "finper" / "src"
if str(FINPER_SRC) not in sys.path:
    sys.path.insert(0, str(FINPER_SRC))

# finper importa diario.settings_app, que está gitignoreado.
settings_app = types.ModuleType("diario.settings_app")
settings_app.MONEDA_BASE = "p"
settings_app.TITULAR_PRINCIPAL = "p"
settings_app.TEMPLATE_HOME = "diario/home.html"
sys.modules["diario.settings_app"] = settings_app

from vvdemo.settings_finper import *  # noqa: E402,F401,F403
from vvdemo.settings_finper import DATABASES, DEMO_SEED_DB  # noqa: E402

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [f"http://{host}" for host in ALLOWED_HOSTS]
DEMO_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
DATABASES["default"]["NAME"] = str(DEMO_SEED_DB)
