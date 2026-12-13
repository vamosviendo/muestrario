import pytest
from django.contrib.auth import get_user_model
from django.core import signing
from django.http import HttpResponse

from src.vvdemo.seed_auth import (
    COOKIE_NAME,
    crear_token,
    eliminar_cookie,
    nombre_cookie,
    publicar_cookie,
    usuario_desde_request,
    usuario_desde_token,
)


User = get_user_model()


@pytest.fixture
def admin(db):
    usuario = User.objects.create_user(username="admin")
    usuario.set_password("clave-demo")
    usuario.save()
    return usuario


class TestCrearToken:
    def test_devuelve_string(self, admin):
        token = crear_token(admin)
        assert isinstance(token, str)
        assert token

    def test_incluye_credenciales(self, admin):
        token = crear_token(admin)
        assert signing.loads(token) == {
            "username": admin.username,
            "password": admin.password,
        }


class TestUsuarioDesdeToken:
    def test_recupera_usuario_a_partir_de_token(self, admin):
        valor = crear_token(admin)
        assert usuario_desde_token(valor) == admin

    def test_con_token_invalido_devuelve_none(self):
        assert usuario_desde_token("no-es-un-token") is None

    def test_cambio_de_password_invalida_el_token(self, admin):
        valor = crear_token(admin)
        admin.set_password("clave-nueva")
        admin.save()
        assert usuario_desde_token(valor) is None

    def test_usuario_inactivo_devuelve_none(self, admin):
        valor = crear_token(admin)
        admin.is_active = False
        admin.save()
        assert usuario_desde_token(valor) is None

    def test_token_vencido_devuelve_none(self, admin, settings):
        token = crear_token(admin)
        settings.DEMO_SEED_ADMIN_TTL_SECONDS = -1
        assert usuario_desde_token(token) is None


class TestUsuarioDesdeRequest:
    def test_sin_cookie_devuelve_none(self, rf):
        assert usuario_desde_request(rf.get("/")) is None

    def test_delega_en_usuario_desde_token(self, rf, admin, mocker):
        spy = mocker.patch(
            "src.vvdemo.seed_auth.usuario_desde_token",
            return_value=admin,
        )
        request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}=firma")

        assert usuario_desde_request(request) == admin
        spy.assert_called_once_with("firma")

    def test_lee_la_cookie(self, admin, rf):
        valor = crear_token(admin)
        request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
        assert usuario_desde_request(request) == admin


class TestNombreCookie:

    def test_nombre_cookie_es_configurable(self, settings):
        settings.DEMO_SEED_ADMIN_COOKIE_NAME = "admin_demo"
        assert nombre_cookie() == "admin_demo"

    def test_si_no_se_especifica_toma_nombre_por_defecto(self, mocker):
        mocker.patch("src.vvdemo.seed_auth.COOKIE_NAME", "admin_demo")
        assert nombre_cookie() == "admin_demo"


class TestPublicarCookie:

    def test_configura_atributos(self, admin, settings):
        settings.DEMO_SEED_ADMIN_TTL_SECONDS = 123
        settings.DEMO_COOKIE_SECURE = True
        settings.DEMO_COOKIE_DOMAIN = "example.test"
        response = HttpResponse("ok")

        publicar_cookie(response, crear_token(admin))

        cookie = response.cookies[COOKIE_NAME]
        assert cookie["httponly"] is True
        assert cookie["samesite"] == "Lax"
        assert cookie["secure"] is True
        assert cookie["domain"] == "example.test"
        assert cookie["path"] == "/"
        assert int(cookie["max-age"]) == 123

    def test_incluye_el_token_como_valor(self, admin, settings):
        settings.DEMO_SEED_ADMIN_TTL_SECONDS = 123
        token = crear_token(admin)
        response = HttpResponse("ok")

        publicar_cookie(response, token)

        assert response.cookies[COOKIE_NAME].value == token


class TestEliminarCookie:

    def test_eliminar_cookie_usa_el_nombre_y_dominio(self, settings):
        settings.DEMO_COOKIE_DOMAIN = "example.test"
        response = HttpResponse("ok")

        eliminar_cookie(response)

        cookie = response.cookies[COOKIE_NAME]
        assert cookie["domain"] == "example.test"
        assert cookie["path"] == "/"
        assert int(cookie["max-age"]) == 0

    def test_elimina_cookie(self, settings):
        settings.DEMO_COOKIE_DOMAIN = "example.test"
        response = HttpResponse("ok")

        eliminar_cookie(response)

        cookie = response.cookies[COOKIE_NAME]
        assert cookie.value == ""
        assert int(cookie["max-age"]) == 0
        assert cookie["expires"] == "Thu, 01 Jan 1970 00:00:00 GMT"
        assert cookie["domain"] == "example.test"
        assert cookie["path"] == "/"
#
#
# def test_login_y_logout_estan_declaradas_en_el_middleware():
#
#     assert LOGIN_PATH == "/__seed/login/"
#     assert LOGOUT_PATH == "/__seed/logout/"
#     assert SeedAdminAuthMiddleware is not None
#
#
# @pytest.mark.django_db
# def test_middleware_autentica_con_cookie_valida(admin, rf):
#
#     valor = crear_token(admin)
#     request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
#     request.user = AnonymousUser()
#     visto = {}
#
#     def get_response(req):
#         visto["user"] = req.user
#         visto["admin"] = req.demo_admin
#         return HttpResponse("ok")
#
#     response = SeedAdminAuthMiddleware(get_response)(request)
#
#     assert response.status_code == 200
#     assert visto["user"] == admin
#     assert visto["admin"] == admin
#
#
# @pytest.mark.django_db
# def test_middleware_ignora_cookie_invalida(rf):
#     request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}=invalida")
#     request.user = AnonymousUser()
#
#     response = SeedAdminAuthMiddleware(
#         lambda req: HttpResponse(req.user.is_authenticated)
#     )(request)
#
#     assert response.content == b"False"
#     assert not hasattr(request, "demo_admin")
#
#
# @pytest.mark.django_db
# def test_middleware_muestra_login(rf):
#     request = rf.get(LOGIN_PATH)
#     request.user = AnonymousUser()
#
#     response = SeedAdminAuthMiddleware(
#         lambda req: pytest.fail("El login no debe llegar a la vista")
#     )(request)
#
#     assert response.status_code == 200
#     contenido = response.content.decode()
#     assert 'id="id_username"' in contenido
#     assert 'id="id_password"' in contenido
#
#
# @pytest.mark.django_db
# def test_middleware_login_valido_publica_cookie(admin, rf):
#     request = rf.post(
#         LOGIN_PATH,
#         {"username": "admin", "password": "clave-demo"},
#     )
#     request.user = AnonymousUser()
#
#     response = SeedAdminAuthMiddleware(
#         lambda req: pytest.fail("El login no debe llegar a la vista")
#     )(request)
#
#     assert response.status_code == 302
#     assert response.url == "/"
#     assert COOKIE_NAME in response.cookies
#     assert usuario_desde_token(response.cookies[COOKIE_NAME].value) == admin
#
#
# @pytest.mark.django_db
# def test_middleware_login_invalido_muestra_error(rf):
#     request = rf.post(
#         LOGIN_PATH,
#         {"username": "admin", "password": "clave-demo"},
#     )
#     request.user = AnonymousUser()
#
#     response = SeedAdminAuthMiddleware(
#         lambda req: pytest.fail("El login no debe llegar a la vista")
#     )(request)
#
#     assert response.status_code == 200
#     assert 'id="id_error_login"' in response.content.decode()
#
#
# @pytest.mark.django_db
# def test_middleware_logout_elimina_cookie(admin, rf):
#     valor = crear_token(admin)
#     request = rf.get(LOGOUT_PATH, HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
#     request.user = admin
#
#     response = SeedAdminAuthMiddleware(
#         lambda req: pytest.fail("El logout no debe llegar a la vista")
#     )(request)
#
#     assert response.status_code == 302
#     assert response.url == "/"
#     assert int(response.cookies[COOKIE_NAME]["max-age"]) == 0
#
#
# @pytest.mark.django_db
# def test_prioridad_sobre_autologin(admin, rf):
#     User.objects.create_user(username="demo")
#     valor = crear_token(admin)
#     request = rf.get("/", HTTP_COOKIE=f"{COOKIE_NAME}={valor}")
#     request.user = AnonymousUser()
#
#     cadena = SeedAdminAuthMiddleware(
#         DemoAutoLoginMiddleware(lambda req: HttpResponse(req.user.username))
#     )
#     response = cadena(request)
#
#     assert response.content == b"admin"
#     assert request.user == admin
#
#
# def test_login_path_no_es_vacio():
#     assert LOGIN_PATH.startswith("/")
#     assert LOGOUT_PATH.startswith("/")
#
#
# def test_request_factory_disponible():
#     assert RequestFactory().get("/").path == "/"
#
#
# def test_override_settings_login(settings):
#     settings.DEMO_SEED_ADMIN_COOKIE_NAME = "x"
#     assert nombre_cookie() == "x"
