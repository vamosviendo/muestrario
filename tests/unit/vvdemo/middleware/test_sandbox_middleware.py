import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.storage import FileSystemStorage
from django.core.signals import setting_changed
from django.db import connections
from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from vvdemo.conf import get_slot_manager
from vvdemo.middleware import SandboxMiddleware
from vvdemo.seed_auth import COOKIE_NAME, crear_token


@pytest.fixture
def rf():
    return RequestFactory()


@pytest.fixture
def estado_db():
    conn = connections["default"]
    db_original = conn.settings_dict["NAME"]
    settings_original = settings.DATABASES["default"]["NAME"]
    try:
        yield
    finally:
        conn.close()
        conn.settings_dict["NAME"] = db_original
        settings.DATABASES["default"]["NAME"] = settings_original


@pytest.fixture
def estado_media():
    original = settings.MEDIA_ROOT
    try:
        yield
    finally:
        settings.MEDIA_ROOT = original
        setting_changed.send(
            sender=settings.__class__,
            setting="MEDIA_ROOT",
            value=original,
            enter=False,
        )


def test_asigna_el_slot(rf, demo_settings, estado_db, estado_media):
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        response = SandboxMiddleware(get_response)(rf.get("/"))

    assert response.status_code == 200
    assert visto["slot"] is not None
    assert len(visto["slot"].sid) == 32
    assert visto["slot"].db_path.exists()


def test_publica_la_cookie_del_sid(rf, demo_settings, estado_db, estado_media):
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        response = SandboxMiddleware(get_response)(rf.get("/"))

    cookie = response.cookies["demo_sid"]
    assert cookie.value == visto["slot"].sid
    assert int(cookie["max-age"]) == 1800


def test_cambia_la_conexion_durante_la_vista(rf, demo_settings, estado_db, estado_media):
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["db"] = connections["default"].settings_dict["NAME"]
        visto["db_setting"] = settings.DATABASES["default"]["NAME"]
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

    assert visto["db"] == str(visto["slot"].db_path)
    assert visto["db_setting"] == str(visto["slot"].db_path)


def test_restaura_la_conexion_al_terminar(rf, demo_settings, estado_db, estado_media):
    original_db = connections["default"].settings_dict["NAME"]
    original_db_setting = settings.DATABASES["default"]["NAME"]
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["db_durante"] = connections["default"].settings_dict["NAME"]
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

        assert visto["db_durante"] == str(visto["slot"].db_path)
        assert connections["default"].settings_dict["NAME"] == original_db
        assert settings.DATABASES["default"]["NAME"] == original_db_setting


def test_cambia_media_root_durante_la_vista(rf, demo_settings, estado_db, estado_media):
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["media"] = settings.MEDIA_ROOT
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

    assert visto["media"] == visto["slot"].media_path


def test_restaura_media_root_al_terminar(rf, demo_settings, estado_db, estado_media):
    original_media = settings.MEDIA_ROOT
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["media_durante"] = settings.MEDIA_ROOT
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

        assert visto["media_durante"] == visto["slot"].media_path
        assert settings.MEDIA_ROOT == original_media


def test_actualiza_un_storage_existente_durante_la_vista(rf, demo_settings, estado_db, estado_media):
    storage = FileSystemStorage()

    original_storage = storage.location
    assert original_storage == str(settings.MEDIA_ROOT)

    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["storage"] = storage.location
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

    assert visto["storage"] == str(visto["slot"].media_path)


def test_restaura_un_storage_existente_al_terminar(rf, demo_settings, estado_db, estado_media):
    storage = FileSystemStorage()
    original_storage = storage.location
    visto = {}

    def get_response(request):
        visto["slot"] = request.demo_slot
        visto["storage_durante"] = storage.location
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(rf.get("/"))

        assert visto["storage_durante"] == str(visto["slot"].media_path)
        assert storage.location == original_storage


def test_integrativo_asigna_slot_y_restaura_el_estado(rf, demo_settings):
    original_db = connections["default"].settings_dict["NAME"]
    original_db_setting = settings.DATABASES["default"]["NAME"]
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
        assert settings.DATABASES["default"]["NAME"] == original_db_setting
        assert settings.MEDIA_ROOT == original_media
        assert storage.location == original_storage


def test_reutiliza_el_sid_de_la_cookie(rf, demo_settings):
    sid = "a" * 32
    with override_settings(**demo_settings):
        with get_slot_manager().acquire(sid):
            pass

        request = rf.get("/", HTTP_COOKIE=f"demo_sid={sid}")
        response = SandboxMiddleware(lambda req: HttpResponse(req.demo_sid))(request)

        assert request.demo_sid == sid
        assert response.content == sid.encode()
        assert response.cookies["demo_sid"].value == sid


def test_reemplaza_una_cookie_invalida(rf, demo_settings):
    with override_settings(**demo_settings):
        request = rf.get("/", HTTP_COOKIE="demo_sid=invalido")
        response = SandboxMiddleware(lambda req: HttpResponse("ok"))(request)

        assert len(request.demo_sid) == 32
        assert request.demo_sid.isalnum()
        assert response.cookies["demo_sid"].value == request.demo_sid


def test_reset_elimina_el_slot_y_las_cookies(rf, demo_settings, slots_root):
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


def test_devuelve_503_si_no_hay_slots(rf, demo_settings, slots_root):
    sid = "a" * 32
    with override_settings(**{**demo_settings, "DEMO_MAX_SLOTS": 1}):
        with get_slot_manager().acquire(sid):
            response = SandboxMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))

        assert response.status_code == 503
        assert slots_root.joinpath(sid).exists()


def test_restaura_el_estado_si_la_vista_falla(rf, demo_settings):
    original_db = connections["default"].settings_dict["NAME"]
    original_media = settings.MEDIA_ROOT

    def get_response(request):
        raise RuntimeError("falla")

    with override_settings(**demo_settings):
        with pytest.raises(RuntimeError):
            SandboxMiddleware(get_response)(rf.get("/"))

        assert connections["default"].settings_dict["NAME"] == original_db
        assert settings.MEDIA_ROOT == original_media


def test_cookie_tiene_atributos_de_seguridad(rf, demo_settings, estado_db, estado_media):
    with override_settings(
        **{
            **demo_settings,
            "DEMO_COOKIE_NAME": "custom_sid",
            "DEMO_COOKIE_DOMAIN": "example.test",
            "DEMO_COOKIE_SECURE": True,
        }
    ):
        response = SandboxMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))

    cookie = response.cookies["custom_sid"]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["secure"] is True
    assert cookie["domain"] == "example.test"
    assert cookie["path"] == "/"
    assert int(cookie["max-age"]) == 1800


def test_reset_elimina_cookies_con_el_dominio_configurado(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_COOKIE_DOMAIN": "example.test"}):
        response = SandboxMiddleware(
            lambda req: pytest.fail("El reset no debe llamar a la vista"),
        )(rf.get("/__demo/reset/"))

    for nombre in ("demo_sid", "sessionid"):
        cookie = response.cookies[nombre]
        assert cookie["domain"] == "example.test"
        assert cookie["path"] == "/"
        assert int(cookie["max-age"]) == 0


def test_no_publica_cookie_si_no_hay_slots(rf, demo_settings):
    sid = "a" * 32
    with override_settings(**{**demo_settings, "DEMO_MAX_SLOTS": 1}):
        with get_slot_manager().acquire(sid):
            response = SandboxMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))

    assert response.status_code == 503
    assert settings.DEMO_COOKIE_NAME not in response.cookies


def test_no_resetea_con_post(rf, demo_settings):
    with override_settings(**demo_settings):
        request = rf.post("/__demo/reset/")
        response = SandboxMiddleware(lambda req: HttpResponse(req.demo_sid))(request)

    assert response.status_code == 200
    assert response.content.decode() == request.demo_sid


def test_emite_setting_changed_para_media_root(rf, demo_settings):
    eventos = []

    def receptor(sender, setting, value, enter, **kwargs):
        eventos.append((setting, value, enter))

    setting_changed.connect(receptor)
    try:
        with override_settings(**demo_settings):
            original_media = settings.MEDIA_ROOT
            SandboxMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))
    finally:
        setting_changed.disconnect(receptor)

    eventos_media = [evento for evento in eventos if evento[0] == "MEDIA_ROOT"]
    assert len(eventos_media) == 2
    assert eventos_media[0][2] is True
    assert eventos_media[1][2] is False
    assert eventos_media[1][1] == original_media


@pytest.mark.django_db
def test_rutas_de_seed_no_adquieren_slot(rf, demo_settings, slots_root):
    with override_settings(**demo_settings):
        response = SandboxMiddleware(
            lambda req: HttpResponse(req.path)
        )(rf.get("/__seed/login/"))

    assert response.status_code == 200
    assert not slots_root.exists()


@pytest.mark.django_db
def test_cookie_de_admin_no_adquiere_slot(rf, demo_settings, slots_root):
    admin = get_user_model().objects.create_superuser(
        username="admin-seed",
        email="admin@example.test",
        password="clave-segura",
    )
    token = crear_token(admin)

    with override_settings(**demo_settings):
        response = SandboxMiddleware(
            lambda req: HttpResponse(req.path)
        )(rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={token}"))

    assert response.status_code == 200
    assert not slots_root.exists()
    assert "demo_sid" not in response.cookies


@pytest.mark.django_db
def test_admin_no_cambia_db_ni_media(rf, demo_settings):
    admin = get_user_model().objects.create_superuser(
        username="admin-seed",
        email="admin@example.test",
        password="clave-segura",
    )
    token = crear_token(admin)
    db_original = connections["default"].settings_dict["NAME"]
    media_original = settings.MEDIA_ROOT
    visto = {}

    def get_response(request):
        visto["db"] = connections["default"].settings_dict["NAME"]
        visto["media"] = settings.MEDIA_ROOT
        return HttpResponse("ok")

    with override_settings(**demo_settings):
        SandboxMiddleware(get_response)(
            rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={token}")
        )

    assert visto["db"] == db_original
    assert visto["media"] == media_original
