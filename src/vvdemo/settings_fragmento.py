import os
from pathlib import Path

from escritor.settings.production import *  # noqa: F401,F403
from escritor.settings.production import INSTALLED_APPS  # noqa: E402,F401

from vvdemo.utils.settings_utils import csrf_origins, env_bool, hosts_from_env, required_env


DEBUG = False
DEMO_HOST = os.environ.get("DEMO_HOST", "fragmento.hernandotejedor.com.ar")
globals()["SECRET_KEY"] = required_env("DJANGO_SECRET_KEY")
ALLOWED_HOSTS = hosts_from_env("DJANGO_ALLOWED_HOSTS", f"{DEMO_HOST},localhost,127.0.0.1")

DEMO_PROJECT = "fragmento"
DEMO_SEED_DB = Path(os.environ.get("DEMO_SEED_DB", "/data/demo/fragmento/seed/db.sqlite3"))
DEMO_SEED_MEDIA = Path(os.environ.get("DEMO_SEED_MEDIA", "/data/demo/fragmento/seed/media"))
DEMO_SLOTS_ROOT = Path(os.environ.get("DEMO_SLOTS_ROOT", "/data/demo/slots/fragmento"))
DEMO_TTL_SECONDS = int(os.environ.get("DEMO_TTL_SECONDS", 1800))
DEMO_MAX_SLOTS = int(os.environ.get("DEMO_MAX_SLOTS", 20))
DEMO_COOKIE_NAME = os.environ.get("DEMO_COOKIE_NAME", "demo_sid")
DEMO_COOKIE_DOMAIN = os.environ.get("DEMO_COOKIE_DOMAIN", "")
DEMO_COOKIE_SECURE = env_bool("DEMO_COOKIE_SECURE", True)
DEMO_RESET_PATH = os.environ.get("DEMO_RESET_PATH", "/__demo/reset/")
DEMO_BANNER_TEXT = os.environ.get(
    "DEMO_BANNER_TEXT",
    "Demo efímera de fragmento. Los cambios se descartan al reiniciar.",
)
DEMO_ALLOW_RESET = True
DEMO_USERNAME = os.environ.get("DEMO_USERNAME", "demo")
DEMO_SEED_ADMIN_TTL_SECONDS = int(
    os.environ.get("DEMO_SEED_ADMIN_TTL_SECONDS", 8 * 60 * 60)
)
DEMO_SEED_ADMIN_COOKIE_NAME = os.environ.get(
    "DEMO_SEED_ADMIN_COOKIE_NAME", "demo_seed_admin"
)


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": str(DEMO_SEED_DB),
        "OPTIONS": {"timeout": 20},
    }
}
MEDIA_ROOT = DEMO_SEED_MEDIA
WAGTAILADMIN_BASE_URL = f"https://{DEMO_HOST}"
WAGTAIL_SITE_NAME = "fragmento demo"

INSTALLED_APPS = [*INSTALLED_APPS, "vvdemo"]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "vvdemo.middleware.AdminBlockMiddleware",
    "vvdemo.middleware.SandboxMiddleware",
    "vvdemo.middleware.MediaMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "vvdemo.middleware.SeedAdminAuthMiddleware",
    "vvdemo.middleware.DemoAutoLoginMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "wagtail.contrib.redirects.middleware.RedirectMiddleware",
    "vvdemo.middleware.BannerMiddleware",
]

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
CSRF_TRUSTED_ORIGINS = csrf_origins(ALLOWED_HOSTS)
SESSION_COOKIE_SECURE = DEMO_COOKIE_SECURE
CSRF_COOKIE_SECURE = DEMO_COOKIE_SECURE
