import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src" / "fragmento" / "src"))

from escritor.settings.dev import *  # noqa: E402,F401,F403
from escritor.settings.dev import BASE_DIR, INSTALLED_APPS  # noqa: E402

INSTALLED_APPS = [*INSTALLED_APPS, "catalogo", "vvdemo"]
ALLOWED_HOSTS = ["*"]

DEMO_SEED_DB = Path(BASE_DIR) / "demo_seed.sqlite3"
DEMO_SEED_MEDIA = Path(BASE_DIR) / "demo_seed_media"
DEMO_SLOTS_ROOT = Path(BASE_DIR) / "demo_slots"
DEMO_TTL_SECONDS = 1800
DEMO_MAX_SLOTS = 20
