import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse
from django.test import override_settings

from vvdemo.middleware import DemoAutoLoginMiddleware


@pytest.mark.django_db
def test_asigna_y_autentica_el_usuario_demo(rf):
    get_user_model().objects.create_user(username="demo", password="demo")

    request = rf.get("/")
    request.user = AnonymousUser()
    response = DemoAutoLoginMiddleware(lambda req: HttpResponse(req.user.username))(request)

    assert response.content == b"demo"
    assert request.user.is_authenticated
    assert request.user.backend == "django.contrib.auth.backends.ModelBackend"


@pytest.mark.django_db
def test_sin_usuario_demo_no_falla_y_deja_anonymous(rf):
    request = rf.get("/")
    request.user = AnonymousUser()

    response = DemoAutoLoginMiddleware(
        lambda req: HttpResponse(req.user.username)
    )(request)

    assert response.content == b""
    assert not request.user.is_authenticated


@pytest.mark.django_db
def test_usuario_asignado_tiene_backend(rf):
    get_user_model().objects.create_user(username="demo")

    request = rf.get("/")
    request.user = AnonymousUser()

    DemoAutoLoginMiddleware(lambda req: HttpResponse("ok"))(request)

    assert request.user.backend == "django.contrib.auth.backends.ModelBackend"


@pytest.mark.django_db
def test_no_reemplaza_usuario_autenticado(rf):
    get_user_model().objects.create_user(username="demo")
    otro = get_user_model().objects.create_user(username="otro")

    request = rf.get("/")
    request.user = otro

    response = DemoAutoLoginMiddleware(
        lambda req: HttpResponse(req.user.username)
    )(request)

    assert response.content == b"otro"
    assert request.user == otro


@pytest.mark.django_db
def test_con_path_reset_no_autentica(rf):
    get_user_model().objects.create_user(username="demo")

    request = rf.get("/reset-demo/")
    request.user = AnonymousUser()

    with override_settings(DEMO_RESET_PATH="/reset-demo/"):
        response = DemoAutoLoginMiddleware(
            lambda req: HttpResponse(req.user.username)
        )(request)

    assert response.content == b""
    assert not request.user.is_authenticated


@pytest.mark.django_db
def test_usa_el_username_configurado(rf):
    get_user_model().objects.create_user(username="visitante")

    request = rf.get("/")
    request.user = AnonymousUser()

    with override_settings(DEMO_USERNAME="visitante"):
        response = DemoAutoLoginMiddleware(
            lambda req: HttpResponse(req.user.username)
        )(request)

    assert response.content == b"visitante"
    assert request.user.username == "visitante"


@pytest.mark.django_db
def test_auto_login_se_omite_en_reset(rf):
    get_user_model().objects.create_user(username="demo", password="demo")

    request = rf.get("/__demo/reset/")
    request.user = AnonymousUser()
    response = DemoAutoLoginMiddleware(
        lambda req: HttpResponse(str(req.user.is_authenticated)),
    )(request)

    assert response.content == b"False"
