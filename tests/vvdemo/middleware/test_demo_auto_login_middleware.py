import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.http import HttpResponse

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


# Tomar tests restantes de scratch_2.md

