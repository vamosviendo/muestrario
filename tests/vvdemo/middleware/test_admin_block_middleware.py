from django.http import HttpResponse

import pytest

from vvdemo.middleware import AdminBlockMiddleware


@pytest.mark.parametrize(
    "path",
    ["/admin", "/admin/", "/admin/login/", "/django-admin", "/django-admin/"],
)
def test_bloquea_rutas_prohibidas(rf, path):
    response = AdminBlockMiddleware(lambda req: HttpResponse("ok"))(rf.get(path))
    assert response.status_code == 403


def test_permite_otras_rutas(rf):
    response = AdminBlockMiddleware(lambda req: HttpResponse("ok"))(rf.get("/"))
    assert response.status_code == 200


def test_permite_otras_rutas_que_incluyan_prefijo(rf):
    response = AdminBlockMiddleware(lambda req: HttpResponse("ok"))(rf.get("/administracion"))

    assert response.status_code == 200

