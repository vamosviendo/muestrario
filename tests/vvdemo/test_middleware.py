from types import SimpleNamespace

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core.files.storage import FileSystemStorage
from django.db import connections
from django.http import HttpResponse, StreamingHttpResponse
from django.test import RequestFactory, override_settings

from vvdemo.conf import get_slot_manager
from vvdemo.middleware import (
    AdminBlockMiddleware,
    BannerMiddleware,
    DemoAutoLoginMiddleware,
    MediaMiddleware,
    ReadOnlyMiddleware,
    SandboxMiddleware,
)


@pytest.fixture
def rf():
    return RequestFactory()


@pytest.fixture
def demo_settings(seed_root, slots_root):
    return {
        "DEMO_SLOTS_ROOT": slots_root,
        "DEMO_SEED_DB": seed_root / "db.sqlite3",
        "DEMO_SEED_MEDIA": seed_root / "media",
        "DEMO_TTL_SECONDS": 1800,
        "DEMO_MAX_SLOTS": 20,
        "DEMO_COOKIE_NAME": "demo_sid",
        "DEMO_COOKIE_DOMAIN": "",
        "DEMO_COOKIE_SECURE": False,
        "DEMO_RESET_PATH": "/__demo/reset/",
        "DEMO_BANNER_TEXT": "Demo efímera",
        "DEMO_ALLOW_RESET": True,
        "DEMO_USERNAME": "demo",
    }


def test_sandbox_asigna_slot_y_restaura_el_estado(rf, demo_settings):
    original_db = connections["default"].settings_dict["NAME"]
    original_media = settings.MEDIA_ROOT
    storage = FileSystemStorage()
    original_storage = storage.location
    vistos = {}

    def get_response(request):
        vistos["slot"] = request.demo_slot
        vistos["db"] = connections["default"].settings_dict["NAME"]
        vistos["media"] = settings.MEDIA_ROOT
        vistos["storage"] = storage.location
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        response = SandboxMiddleware(get_response)(rf.get("/"))

        assert response.status_code == 200
        assert vistos["db"] == str(vistos["slot"].db_path)
        assert vistos["media"] == vistos["slot"].media_path
        assert vistos["storage"] == str(vistos["slot"].media_path)
        assert response.cookies["demo_sid"].value == vistos["slot"].sid
        assert int(response.cookies["demo_sid"]["max-age"]) == 1800

        assert connections["default"].settings_dict["NAME"] == original_db
        assert settings.MEDIA_ROOT == original_media
        assert storage.location == original_storage


def test_sandbox_reutiliza_el_sid_de_la_cookie(rf, demo_settings):
    sid = "a" * 32
    with override_settings(**demo_settings):
        with get_slot_manager().acquire(sid):
            pass

        request = rf.get("/", HTTP_COOKIE=f"demo_sid={sid}")
        response = SandboxMiddleware(lambda req: HttpResponse(req.demo_sid))(request)

        assert request.demo_sid == sid
        assert response.content == sid.encode()
        assert response.cookies["demo_sid"].value == sid


def test_sandbox_reemplaza_una_cookie_invalida(rf, demo_settings):
    with override_settings(**demo_settings):
        request = rf.get("/", HTTP_COOKIE="demo_sid=invalido")
        response = SandboxMiddleware(lambda req: HttpResponse("ok"))(request)

        assert len(request.demo_sid) == 32
        assert request.demo_sid.isalnum()
        assert response.cookies["demo_sid"].value == request.demo_sid


def test_sandbox_reset_elimina_el_slot_y_las_cookies(rf, demo_settings, slots_root):
    sid = "a" * 32
    with override_settings(**demo_settings):
        with get_slot_manager().acquire(sid):
            pass

        request = rf.get(
            "/__demo/reset/",
            HTTP_COOKIE=f"demo_sid={sid}; sessionid=abc",
        )
        response = SandboxMiddleware(
            lambda req: pytest.fail("El reset no debe llamar a la vista"),
        )(request)

        assert response.status_code == 302
        assert response.url == "/"
        assert not (slots_root / sid).exists()
        assert int(response.cookies["demo_sid"]["max-age"]) == 0
        assert int(response.cookies["sessionid"]["max-age"]) == 0


def test_sandbox_devuelve_503_si_no_hay_slots(rf, demo_settings, slots_root):
    sid = "a" * 32
    with override_settings(**{**demo_settings, "DEMO_MAX_SLOTS": 1}):
        with get_slot_manager().acquire(sid):
            response = SandboxMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))

        assert response.status_code == 503
        assert slots_root.joinpath(sid).exists()


def test_sandbox_restaura_el_estado_si_la_vista_falla(rf, demo_settings):
    original_db = connections["default"].settings_dict["NAME"]
    original_media = settings.MEDIA_ROOT

    def get_response(request):
        raise RuntimeError("falla")

    with override_settings(**demo_settings):
        with pytest.raises(RuntimeError):
            SandboxMiddleware(get_response)(rf.get("/"))

        assert connections["default"].settings_dict["NAME"] == original_db
        assert settings.MEDIA_ROOT == original_media


@pytest.mark.parametrize(
    "path",
    ["/admin", "/admin/", "/admin/login/", "/django-admin", "/django-admin/"],
)
def test_admin_block_devuelve_403(rf, path):
    response = AdminBlockMiddleware(lambda req: HttpResponse("ok"))(rf.get(path))
    assert response.status_code == 403


def test_admin_block_permite_otras_rutas(rf):
    response = AdminBlockMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))
    assert response.status_code == 200


def test_read_only_solo_permite_metodos_seguros(rf):
    middleware = ReadOnlyMiddleware(lambda req: HttpResponse("ok"))

    response = middleware(rf.post("/"))
    assert response.status_code == 405
    assert response["Allow"] == "GET, HEAD, OPTIONS"

    for method in ("get", "head", "options"):
        assert middleware(getattr(rf, method)("/")).status_code == 200


@pytest.mark.django_db
def test_auto_login_asigna_el_usuario_demo(rf):
    get_user_model().objects.create_user(username="demo", password="demo")

    request = rf.get("/")
    request.user = AnonymousUser()
    response = DemoAutoLoginMiddleware(lambda req: HttpResponse(req.user.username))(request)

    assert response.content == b"demo"
    assert request.user.is_authenticated


def test_media_sirve_archivos_del_slot(rf, seed_root):
    request = rf.get("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    try:
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"imagen"
    finally:
        response.close()


def test_media_devuelve_404_sin_slot(rf):
    response = MediaMiddleware(lambda req: HttpResponse("no"))(rf.get("/media/foto.txt"))
    assert response.status_code == 404


def test_media_bloquea_path_traversal(rf, seed_root):
    request = rf.get("/media/../secreto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    assert response.status_code == 404


def test_media_rechaza_metodos_no_seguros(rf, seed_root):
    request = rf.post("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    assert response.status_code == 405


def test_banner_inyecta_html_y_reset(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

        assert b'id="id_demo_banner"' in response.content
        assert b"/__demo/reset/" in response.content
        assert response.content.endswith(b"</body></html>")


def test_banner_sin_reset_para_sitio_de_solo_lectura(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_ALLOW_RESET": False}):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

        assert b'id="id_demo_banner"' in response.content
        assert b"/__demo/reset/" not in response.content


def test_banner_ignora_respuestas_no_html(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("Hola", content_type="text/plain"),
        )(rf.get("/"))

        assert response.content == b"Hola"


def test_banner_ignora_respuestas_streaming(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: StreamingHttpResponse(iter([b"<html><body>Hola</body></html>"]), content_type="text/html"),
        )(rf.get("/"))

        assert b"id_demo_banner" not in b"".join(response.streaming_content)


def test_banner_no_se_inyecta_en_el_reset(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/__demo/reset/"))

        assert b"id_demo_banner" not in response.content
