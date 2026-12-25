from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.utils.crypto import constant_time_compare

User = get_user_model()


COOKIE_NAME = "demo_seed_admin"
LOGIN_PATH = "/__seed/login/"
LOGOUT_PATH = "/__seed/logout/"


def crear_token(usuario):
    return signing.dumps({"uid": usuario.pk, "password": usuario.password})


def eliminar_cookie(response):
    domain = getattr(settings, "DEMO_COOKIE_DOMAIN", "") or None
    response.delete_cookie(nombre_cookie(), path="/", domain=domain)
    return response


def nombre_cookie():
    return getattr(settings, "DEMO_SEED_ADMIN_COOKIE_NAME", COOKIE_NAME)


def publicar_cookie(response, firma):
    response.set_cookie(
        nombre_cookie(),
        firma,
        httponly=True,
        samesite="Lax",
        secure=settings.DEMO_COOKIE_SECURE,
        domain=settings.DEMO_COOKIE_DOMAIN,
        path="/",
        max_age=_ttl(),
    )

    return response


def usuario_desde_token(firma):
    try:
        datos = signing.loads(firma, max_age=_ttl())
        user = User.objects.get(pk=datos["uid"])
    except (
            signing.BadSignature,
            KeyError,
            TypeError,
            ValueError,
            User.DoesNotExist
    ):
        return None

    if not user.is_active:
        return None
    if not user.is_superuser:
        return None

    if not constant_time_compare(datos["password"], user.password):
        return None

    return user


def usuario_desde_request(request):
    return usuario_desde_token(
        request.COOKIES.get(nombre_cookie())
    )


def _ttl():
    return int(getattr(settings, "DEMO_SEED_ADMIN_TTL_SECONDS", 8 * 60 * 60))
