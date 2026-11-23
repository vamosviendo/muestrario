import uuid

from django.conf import settings
from django.core.signals import setting_changed
from django.db import connections
from django.http import HttpResponse, HttpResponseRedirect

from vvdemo.conf import get_slot_manager
from vvdemo.slots import SID_RE, SlotNoDisponible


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
        if request.path == settings.DEMO_RESET_PATH and request.method in ("GET", "HEAD"):
            sid = request.COOKIES.get(settings.DEMO_COOKIE_NAME)
            if sid and SID_RE.fullmatch(sid):
                get_slot_manager().reset(sid)

            response = HttpResponseRedirect("/")
            cookie_kwargs = {"path": "/"}
            domain = getattr(settings, "DEMO_COOKIE_DOMAIN", "")
            if domain:
                cookie_kwargs["domain"] = domain

            response.delete_cookie(settings.DEMO_COOKIE_NAME, **cookie_kwargs)
            response.delete_cookie(settings.SESSION_COOKIE_NAME, **cookie_kwargs)
            return response

        sid = request.COOKIES.get(settings.DEMO_COOKIE_NAME)

        if not sid or not SID_RE.fullmatch(sid):
            sid = uuid.uuid4().hex

        try:
            with get_slot_manager().acquire(sid) as slot:
                request.demo_slot = slot
                request.demo_sid = sid

                original_db = connections["default"].settings_dict["NAME"]
                original_db_setting = settings.DATABASES["default"]["NAME"]
                original_media_root = settings.MEDIA_ROOT

                connections["default"].close()
                connections["default"].settings_dict["NAME"] = str(slot.db_path)
                settings.DATABASES["default"]["NAME"] = str(slot.db_path)
                settings.MEDIA_ROOT = slot.media_path
                setting_changed.send(
                    sender=settings.__class__,
                    setting="MEDIA_ROOT",
                    value=slot.media_path,
                    enter=True,
                )

                try:
                    response = self.get_response(request)
                finally:
                    connections["default"].close()
                    connections["default"].settings_dict["NAME"] = original_db
                    settings.DATABASES["default"]["NAME"] = original_db_setting
                    settings.MEDIA_ROOT = original_media_root
                    setting_changed.send(
                        sender=settings.__class__,
                        setting="MEDIA_ROOT",
                        value=original_media_root,
                        enter=False,
                    )

        except SlotNoDisponible:
            response = HttpResponse(
                "No hay demos disponibles en este momento. Intente más tarde.",
                status=503,
                content_type="text/plain",
            )

        response.set_cookie(
            settings.DEMO_COOKIE_NAME,
            sid,
            max_age=settings.DEMO_TTL_SECONDS,
            httponly=True,
            samesite="Lax",
            secure=bool(getattr(settings, "DEMO_COOKIE_SECURE", False)),
            domain=getattr(settings, "DEMO_COOKIE_DOMAIN", "") or None,
            path="/",
        )

        return response


class AdminBlockMiddleware:
    pass


class BannerMiddleware:
    pass


class DemoAutoLoginMiddleware:
    pass


class MediaMiddleware:
    pass


class ReadOnlyMiddleware:
    pass
