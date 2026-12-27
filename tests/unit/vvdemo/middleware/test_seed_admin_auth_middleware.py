from contextlib import contextmanager

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse

import vvdemo.middleware as middleware_module
from vvdemo.middleware import DemoAutoLoginMiddleware, SeedAdminAuthMiddleware
from vvdemo.seed_auth import (
    crear_token,
    COOKIE_NAME,
    LOGIN_PATH,
    LOGOUT_PATH,
    usuario_desde_token)


pytestmark = pytest.mark.django_db


User = get_user_model()


def test_middleware_autentica_con_cookie_valida(admin, rf):

    valor = crear_token(admin)
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
    request.user = AnonymousUser()
    visto = {}

    def get_response(req):
        visto["user"] = req.user
        visto["admin"] = req.demo_admin
        return HttpResponse("ok")

    response = SeedAdminAuthMiddleware(get_response)(request)

    assert response.status_code == 200
    assert visto["user"] == admin
    assert visto["admin"] == admin


def test_middleware_ignora_cookie_invalida(rf):
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}=invalida")
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: HttpResponse(req.user.is_authenticated)
    )(request)

    assert response.content == b"False"
    assert not hasattr(request, "demo_admin")


def test_middleware_muestra_login(rf):
    request = rf.get(LOGIN_PATH)
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: pytest.fail("El login no debe llegar a la vista")
    )(request)

    assert response.status_code == 200
    contenido = response.content.decode()
    assert 'id="id_username"' in contenido
    assert 'id="id_password"' in contenido


def test_middleware_login_valido_publica_cookie(admin, rf):
    request = rf.post(
        LOGIN_PATH,
        {"username": "admin", "password": "clave-demo"},
    )
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: pytest.fail("El login no debe llegar a la vista")
    )(request)

    assert response.status_code == 302
    assert response.url == "/"
    assert COOKIE_NAME in response.cookies
    assert usuario_desde_token(response.cookies[COOKIE_NAME].value) == admin


def test_middleware_login_invalido_muestra_error(rf):
    request = rf.post(
        LOGIN_PATH,
        {"username": "admin", "password": "clave-demo"},
    )
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: pytest.fail("El login no debe llegar a la vista")
    )(request)

    assert response.status_code == 200
    assert 'id="id_error_login"' in response.content.decode()


def test_middleware_logout_elimina_cookie(admin, rf):
    valor = crear_token(admin)
    request = rf.get(LOGOUT_PATH, HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
    request.user = admin

    response = SeedAdminAuthMiddleware(
        lambda req: pytest.fail("El logout no debe llegar a la vista")
    )(request)

    assert response.status_code == 302
    assert response.url == "/"
    assert int(response.cookies[COOKIE_NAME]["max-age"]) == 0


def test_prioridad_sobre_autologin(admin, rf):
    User.objects.create_user(username="demo")
    valor = crear_token(admin)
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
    request.user = AnonymousUser()

    cadena = SeedAdminAuthMiddleware(
        DemoAutoLoginMiddleware(lambda req: HttpResponse(req.user.username))
    )
    response = cadena(request)

    assert response.content == b"admin"
    assert request.user == admin


def test_middleware_login_de_usuario_comun_no_publica_cookie(rf):
    User.objects.create_user(username="comun", password="clave-demo")
    request = rf.post(
        LOGIN_PATH,
        {"username": "comun", "password": "clave-demo"},
    )
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: pytest.fail("El login no debe llegar a la vista")
    )(request)

    assert response.status_code == 200
    assert 'id="id_error_login"' in response.content.decode()
    assert COOKIE_NAME not in response.cookies


def test_middleware_elimina_cookie_invalida(rf):
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}=invalida")
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: HttpResponse("ok")
    )(request)

    assert response.status_code == 200
    assert int(response.cookies[COOKIE_NAME]["max-age"]) == 0


def test_middleware_elimina_cookie_expirada(admin, rf, settings):
    valor = crear_token(admin)
    settings.DEMO_SEED_ADMIN_TTL_SECONDS = -1
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
    request.user = AnonymousUser()

    response = SeedAdminAuthMiddleware(
        lambda req: HttpResponse("ok")
    )(request)

    assert response.status_code == 200
    assert int(response.cookies[COOKIE_NAME]["max-age"]) == 0


def test_middleware_bloquea_seed_para_admin(admin, rf, monkeypatch):
    request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={crear_token(admin)}")
    request.user = AnonymousUser()
    eventos = []

    @contextmanager
    def bloqueo_falso():
        eventos.append("bloquea")
        yield
        eventos.append("libera")

    monkeypatch.setattr(middleware_module, "bloqueo_seed_actual", bloqueo_falso)

    def get_response(req):
        eventos.append("vista")
        return HttpResponse("ok")

    response = SeedAdminAuthMiddleware(get_response)(request)

    assert response.status_code == 200
    assert eventos == ["bloquea", "vista", "libera"]


def test_middleware_no_bloquea_seed_para_visitante(rf, monkeypatch):
    eventos = []

    @contextmanager
    def bloqueo_falso():
        eventos.append("bloquea")
        yield

    monkeypatch.setattr(middleware_module, "bloqueo_seed_actual", bloqueo_falso)
    request = rf.get("/")
    request.user = AnonymousUser()

    def get_response(req):
        eventos.append("vista")
        return HttpResponse("ok")

    SeedAdminAuthMiddleware(get_response)(request)

    assert eventos == ["vista"]
