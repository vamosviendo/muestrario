import uuid
from contextlib import contextmanager

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core.exceptions import SuspiciousFileOperation
from django.core.signals import setting_changed
from django.db import connections
from django.http import HttpResponse, HttpResponseRedirect
from django.http.response import (
    Http404,
    HttpResponseForbidden,
    HttpResponseNotAllowed,
    HttpResponseNotFound,
)
from django.shortcuts import render
from django.template.loader import render_to_string
from django.views.static import serve

from vvdemo.conf import bloqueo_seed_actual, get_slot_manager
from vvdemo.seed_auth import (
    crear_token,
    eliminar_cookie,
    LOGIN_PATH,
    LOGOUT_PATH,
    nombre_cookie,
    publicar_cookie,
    usuario_desde_request,
)
from vvdemo.slots import SidInvalido, SlotNoDisponible, validar_sid


class SandboxMiddleware:
    """Aísla cada visitante en un slot de demostración y gestiona su reset.

    Resuelve el SID desde la cookie ``DEMO_COOKIE_NAME`` (o genera un UUID si
    falta o es inválido), adquiere el slot correspondiente y, durante la
    vista, apunta la conexión ``default`` y ``MEDIA_ROOT`` a la base y al
    media del slot. Al terminar restaura el estado previo (también si la vista
    lanza) y publica la cookie del SID.

    Intercepta ``DEMO_RESET_PATH`` (sólo GET/HEAD) antes del URLconf: borra el
    slot, elimina las cookies de demo y de sesión, y redirige a ``/``.

    Si no hay slots disponibles responde 503 en texto plano. Debe ubicarse
    antes de ``SessionMiddleware`` y de ``MediaMiddleware`` en la cadena, para
    que ``request.demo_slot`` exista aguas abajo. Emite ``setting_changed``
    para ``MEDIA_ROOT`` al entrar y al salir, de modo que los storages ya
    instanciados recalculen su ``location``.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._es_reset(request):
            return self._reset(request)

        if self._es_seed_path(request):
            return self.get_response(request)

        if usuario_desde_request(request) is not None:
            return self.get_response(request)

        sid = self._resolver_sid(request)
        manager = get_slot_manager()

        try:
            with manager.acquire(sid) as slot:
                return self._con_slot(request, slot, sid)
        except SlotNoDisponible:
            return self._sin_slots()

    @staticmethod
    def _es_reset(request):
        reset_path = getattr(settings, "DEMO_RESET_PATH", "/__demo_reset")
        return request.path == reset_path and request.method in ("GET", "HEAD")

    @staticmethod
    def _es_seed_path(request):
        return (
            request.path in (LOGIN_PATH, LOGOUT_PATH)
            or request.path.startswith("/__seed/")
        )

    @staticmethod
    def _sid_valido(sid):
        try:
            validar_sid(sid)
        except SidInvalido:
            return False
        return True

    def _resolver_sid(self, request):
        cookie_name = getattr(settings, "DEMO_COOKIE_NAME", "demo_sid")
        sid = request.COOKIES.get(cookie_name, "")
        return sid if self._sid_valido(sid) else uuid.uuid4().hex

    def _reset(self, request):
        cookie_name = getattr(settings, "DEMO_COOKIE_NAME", "demo_sid")
        sid = request.COOKIES.get(cookie_name, "")
        if self._sid_valido(sid):
            get_slot_manager().reset(sid)

        response = HttpResponseRedirect("/")
        cookie_kwargs = self._cookie_kwargs()
        response.delete_cookie(settings.DEMO_COOKIE_NAME, **cookie_kwargs)
        response.delete_cookie(settings.SESSION_COOKIE_NAME, **cookie_kwargs)

        return response

    def _con_slot(self, request, slot, sid):
        request.demo_slot = slot
        request.demo_sid = sid

        with self._estado_del_slot(slot):
            response = self.get_response(request)

        self._set_cookie(response, sid)
        return response

    @contextmanager
    def _estado_del_slot(self, slot):
        conn = connections["default"]
        db_anterior = conn.settings_dict["NAME"]
        db_setting_anterior = settings.DATABASES["default"]["NAME"]
        media_anterior = settings.MEDIA_ROOT

        conn.close()
        conn.settings_dict["NAME"] = str(slot.db_path)
        settings.DATABASES["default"]["NAME"] = str(slot.db_path)
        settings.MEDIA_ROOT = slot.media_path
        self._notificar_media(slot.media_path, enter=True)

        try:
            yield
        finally:
            conn.close()
            conn.settings_dict["NAME"] = db_anterior
            settings.DATABASES["default"]["NAME"] = db_setting_anterior
            settings.MEDIA_ROOT = media_anterior
            self._notificar_media(media_anterior, enter=False)

    @staticmethod
    def _notificar_media(valor, enter):
        setting_changed.send(
            sender=settings.__class__,
            setting="MEDIA_ROOT",
            value=valor,
            enter=enter,
        )

    def _set_cookie(self, response, sid):
        response.set_cookie(
            getattr(settings, "DEMO_COOKIE_NAME", "demo_sid"),
            sid,
            max_age=settings.DEMO_TTL_SECONDS,
            httponly=True,
            samesite="Lax",
            secure=bool(getattr(settings, "DEMO_COOKIE_SECURE", False)),
            **self._cookie_kwargs(),
        )

    @staticmethod
    def _sin_slots():
        return HttpResponse(
            "No hay demos disponibles en este momento. Intente más tarde.",
            status=503,
            content_type="text/plain",
        )

    @staticmethod
    def _cookie_kwargs():
        domain = getattr(settings, "DEMO_COOKIE_DOMAIN", "")
        kwargs = {"path": "/"}
        if domain:
            kwargs["domain"] = domain
        return kwargs


class AdminBlockMiddleware:
    """Devuelve 403 para el panel de administración de Django.

    Bloquea exactamente ``/admin`` y ``/django-admin`` y cualquier subruta
    (``/admin/...``), sin afectar prefijos parciales como ``/administracion``.
    El resto de las peticiones pasa al siguiente middleware o a la vista.
    """
    rutas_bloqueadas = ("/admin", "/django-admin")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        for ruta in self.rutas_bloqueadas:
            if request.path == ruta or request.path.startswith(f"{ruta}/"):
                return HttpResponseForbidden(
                    "El panel de administración no está disponible en la demo."
                )
        return self.get_response(request)


class ReadOnlyMiddleware:
    """Restringe el sitio de demostración a métodos de sólo lectura.

    Permite ``GET``, ``HEAD`` y ``OPTIONS``; para cualquier otro método
    responde 405 incluyendo la cabecera ``Allow``. Se usa en demos que no
    deben mutar datos; no reemplaza la autenticación ni la autorización.
    """
    metodos_permitidos = ("GET", "HEAD", "OPTIONS")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        if request.method not in self.metodos_permitidos:
            return HttpResponseNotAllowed(self.metodos_permitidos)

        return self.get_response(request)


class DemoAutoLoginMiddleware:
    """Autentica como usuario de demostración a los visitantes anónimos.

    Si ``request.user`` no está autenticado, busca ``DEMO_USERNAME`` (por
    defecto ``demo``) y, si existe, lo asigna a ``request.user`` con
    ``ModelBackend``. No crea usuarios ni reemplaza a un usuario ya
    autenticado; si el usuario configurado no existe, deja ``AnonymousUser``.

    Se omite en ``DEMO_RESET_PATH`` para no interferir con el cierre de
    sesión. Pensado para proyectos que exigen login.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == getattr(settings, "DEMO_RESET_PATH", "/__demo/reset/"):
            return self.get_response(request)

        if not getattr(request.user, "is_authenticated", False):
            username = getattr(settings, "DEMO_USERNAME", "demo")
            usuario = get_user_model().objects.filter(username=username).first()

            if usuario is not None:
                usuario.backend = "django.contrib.auth.backends.ModelBackend"
                request.user = usuario

        return self.get_response(request)


class MediaMiddleware:
    """Sirve los archivos media del slot del visitante.

    Para rutas bajo ``MEDIA_URL`` (normalizada con barra final) responde con
    ``django.views.static.serve`` usando ``request.demo_slot.media_path`` como
    raíz, sólo para ``GET`` y ``HEAD``. Devuelve 404 si no hay slot, si el
    archivo no existe o si la ruta intenta salir del media, y 405 para otros
    métodos. Las rutas ajenas a ``MEDIA_URL`` pasan al siguiente middleware.

    Depende de que ``SandboxMiddleware`` haya asignado ``request.demo_slot``
    antes en la cadena.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        media_url = settings.MEDIA_URL
        if not media_url.endswith("/"):
            media_url = f"{media_url}/"

        if not request.path.startswith(media_url):
            return self.get_response(request)

        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(("GET", "HEAD"))

        slot = getattr(request, "demo_slot", None)

        if slot is None:
            return HttpResponseNotFound()

        ruta = request.path[len(media_url):]
        try:
            return serve(request, ruta, document_root=slot.media_path)
        except (Http404, SuspiciousFileOperation):
            return HttpResponseNotFound()


class BannerMiddleware:
    """Inyecta el banner de demo en las respuestas HTML.

    Antes de ``</body>`` (o al final si no hay body) inserta la plantilla
    ``vvdemo/banner.html`` con ``DEMO_BANNER_TEXT`` y, si ``DEMO_ALLOW_RESET``
    está activo, el enlace a ``DEMO_RESET_PATH``. Sólo actúa sobre respuestas
    200, no *streaming*, ``text/html``, sin ``Content-Encoding`` y que aún no
    contengan el banner; recalcula ``Content-Length``.

    Se salta el path de reset. Por operar sobre la respuesta, debe ser el
    último middleware de la cadena.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        es_reset_path = request.path == getattr(settings, "DEMO_RESET_PATH", "/__demo/reset/")
        es_streaming = getattr(response, "streaming", False)
        es_codificado = response.has_header("Content-Encoding")
        no_ok = response.status_code != 200
        no_html = not response.get("Content-Type", "").startswith("text/html")

        for condition in (
                es_reset_path,
                es_streaming,
                es_codificado,
                no_ok,
                no_html
        ):
            if condition:
                return response

        if not hasattr(response, "content") or \
                b"id_demo_banner" in response.content:   # ya existe banner
            return response

        banner = render_to_string(
            "vvdemo/banner.html",
            {
                "banner_text": getattr(settings, "DEMO_BANNER_TEXT", "Demo efímera"),
                "allow_reset": bool(getattr(settings, "DEMO_ALLOW_RESET", True)),
                "reset_url": getattr(settings, "DEMO_RESET_PATH", "/__demo/reset/"),
                "demo_seed_admin": bool(getattr(request, "demo_seed_admin", False)),
                "seed_logout_url": LOGOUT_PATH,
            },
            request=request,
        ).encode(response.charset or "utf-8")

        if b"</body>" in response.content:
            contenido = response.content.replace(
                b"</body>", banner + b"</body>", 1
            )
        else:
            contenido = response.content + banner

        response.content = contenido
        response["Content-Length"] = str(len(contenido))

        return response


class SeedAdminAuthMiddleware:
    """ Autentica como admin del seed mediante la cookie firmada.

        Si la cookie contiene un token válido, asigna el usuario a
        ``request.user`` y lo expone en ``request.demo_admin`` antes de
        continuar la cadena. Si el token falta o es inválido, deja
        ``request.user`` como está y no define ``request.demo_admin``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == LOGIN_PATH:
            return self._login(request)

        if request.path == LOGOUT_PATH:
            return self._logout(request)

        usuario = usuario_desde_request(request)

        if usuario is not None:
            request.user = usuario
            request.demo_admin = usuario
            request.demo_seed_admin = True
            with bloqueo_seed_actual():
                response = self.get_response(request)
        else:
            request.demo_seed_admin = False
            response = self.get_response(request)

        if usuario is None and nombre_cookie() in request.COOKIES:
            response = eliminar_cookie(response)

        return response

    def _login(self, request):
        if request.method == "POST":
            usuario = authenticate(
                request=request,
                username=request.POST.get("username", ""),
                password=request.POST.get("password", ""),
            )

            if usuario is not None and usuario.is_active and usuario.is_superuser:
                return publicar_cookie(
                    HttpResponseRedirect("/"),
                    crear_token(usuario),
                )

            return render(
                request,
                "vvdemo/seed_login.html",
                {"error_login": "Usuario o contraseña incorrectos."},
            )

        return render(request, "vvdemo/seed_login.html")

    def _logout(self, request):
        return eliminar_cookie(HttpResponseRedirect("/"))
