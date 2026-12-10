import os
import sys
from pathlib import Path

TESTS_BASE_DIR = Path(__file__).resolve().parent.parent
(TESTS_BASE_DIR / ".pytest").mkdir(exist_ok=True)
FINPER_SRC = TESTS_BASE_DIR / "src" / "finper" / "src"
if str(FINPER_SRC) not in sys.path:
    sys.path.insert(0, str(FINPER_SRC))

os.environ.setdefault("DJANGO_SECRET_KEY", "test-secret-key")
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")

from types import ModuleType

settings_app = ModuleType("diario.settings_app")
setattr(settings_app, "MONEDA_BASE", "p")
setattr(settings_app, "TITULAR_PRINCIPAL", "p")
setattr(settings_app, "TEMPLATE_HOME", "diario/home.html")
sys.modules["diario.settings_app"] = settings_app

from vvdemo.settings_finper import *  # noqa: E402,F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": TESTS_BASE_DIR / ".pytest" / "finper.sqlite3",
        "OPTIONS": {"timeout": 20},
    }
}
INSTALLED_APPS = [*INSTALLED_APPS, "catalogo"]
ALLOWED_HOSTS = ["localhost", "127.0.0.1", "testserver"]
DEBUG = True
DEMO_COOKIE_SECURE = False
DEMO_SEED_DB = TESTS_BASE_DIR / ".pytest" / "finper_seed.sqlite3"
DEMO_SEED_MEDIA = TESTS_BASE_DIR / ".pytest" / "finper_media"
DEMO_SLOTS_ROOT = TESTS_BASE_DIR / ".pytest" / "finper_slots"
DEMO_SEED_ADMIN_COOKIE_NAME = "demo_seed_admin"
DEMO_SEED_ADMIN_TTL_SECONDS = 3600
