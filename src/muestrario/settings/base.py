import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "django-insecure-muestrario-dev")
DEBUG = False
ALLOWED_HOSTS = []

# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'vvmodel',
    'catalogo',
    'vvdemo',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'muestrario.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'muestrario.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': os.environ.get("DJANGO_DB_PATH", BASE_DIR / 'db.sqlite3'),
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'es-ar'
TIME_ZONE = 'America/Argentina/Buenos_Aires'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = Path(os.environ.get("DJANGO_STATIC_ROOT", BASE_DIR / 'staticfiles'))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("DJANGO_MEDIA_ROOT", BASE_DIR / 'media'))

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}

DEMO_BASE_DOMAIN = os.environ.get("DEMO_BASE_DOMAIN", "")
DEMO_SCHEME = os.environ.get("DEMO_SCHEME", "https")
DEMO_PORTS = {}

DEMO_PROJECT = os.environ.get("DEMO_PROJECT", "")
DEMO_SLOTS_ROOT = Path(os.environ.get("DEMO_SLOTS_ROOT", BASE_DIR / 'demo_slots'))
DEMO_SEED_DB = Path(os.environ.get("DEMO_SEED_DB", BASE_DIR / 'demo_seed.sqlite3'))
DEMO_SEED_MEDIA = Path(os.environ.get("DEMO_SEED_MEDIA", BASE_DIR / 'demo_seed_media'))
DEMO_TTL_SECONDS = int(os.environ.get("DEMO_TTL_SECONDS", 1800))
DEMO_MAX_SLOTS = int(os.environ.get("DEMO_MAX_SLOTS", 20))
DEMO_COOKIE_NAME = os.environ.get("DEMO_COOKIE_NAME", "demo_sid")
DEMO_COOKIE_DOMAIN = os.environ.get("DEMO_COOKIE_DOMAIN", "")
DEMO_COOKIE_SECURE = os.environ.get("DEMO_COOKIE_SECURE", "0").lower() in ("1", "true", "yes", "on")
DEMO_RESET_PATH = os.environ.get("DEMO_RESET_PATH", "/__demo/reset/")
DEMO_BANNER_TEXT = os.environ.get(
    "DEMO_BANNER_TEXT",
    "Demo efímera. Los cambios se descartan al finalizar la sesión.",
)
DEMO_ALLOW_RESET = os.environ.get("DEMO_ALLOW_RESET", "1").lower() in ("1", "true", "yes", "on")
DEMO_USERNAME = os.environ.get("DEMO_USERNAME", "demo")
