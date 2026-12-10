"""Settings para levantar fragmento en local durante tests funcionales."""
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[2]
FRAGMENTO_SRC = RAIZ / "src" / "fragmento" / "src"
if str(FRAGMENTO_SRC) not in sys.path:
    sys.path.insert(0, str(FRAGMENTO_SRC))

from vvdemo.settings_fragmento import *  # noqa: E402,F401,F403
from vvdemo.settings_fragmento import DATABASES, DEMO_SEED_DB  # noqa: E402

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
CSRF_TRUSTED_ORIGINS = [f"http://{host}" for host in ALLOWED_HOSTS]
DEMO_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
DATABASES["default"]["NAME"] = str(DEMO_SEED_DB)
