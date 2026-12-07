from types import SimpleNamespace

import pytest
from django.http import HttpResponse
from django.test import override_settings

from vvdemo.middleware import MediaMiddleware


@pytest.mark.django_db
def test_sirve_archivos_del_slot(rf, seed_root):
    request = rf.get("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    try:
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"imagen"
    finally:
        response.close()


def test_devuelve_404_sin_slot(rf):
    response = MediaMiddleware(lambda req: HttpResponse("no"))(rf.get("/media/foto.txt"))
    assert response.status_code == 404


def test_bloquea_path_fuera_del_directorio_permitido_del_slot(rf, seed_root):
    request = rf.get("/media/../secreto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    assert response.status_code == 404


def test_rechaza_metodos_no_seguros(rf, seed_root):
    request = rf.post("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    assert response.status_code == 405


@pytest.mark.parametrize("con_slot", [True, False])
def test_delega_a_la_vista_posts_fuera_de_media(rf, seed_root, con_slot):
    llamadas = []

    def vista(request):
        llamadas.append(request.path)
        return HttpResponse("vista")

    request = rf.post("/")
    if con_slot:
        request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(vista)(request)

    assert response.status_code == 200
    assert llamadas == ["/"]


def test_no_confunde_prefijos_con_media_url(rf, seed_root):
    llamadas = []

    def vista(request):
        llamadas.append(request.path)
        return HttpResponse("vista")

    request = rf.get("/mediax/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(vista)(request)

    assert response.status_code == 200
    assert llamadas == ["/mediax/foto.txt"]


def test_archivo_inexistente_devuelve_404(rf, seed_root):
    request = rf.get("/media/no-existe.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("vista"))(request)

    assert response.status_code == 404


@pytest.mark.django_db
def test_url_sin_barra_final_sirve_archivos(rf, seed_root):
    request = rf.get("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    with override_settings(MEDIA_URL="/media"):
        response = MediaMiddleware(lambda req: HttpResponse("vista"))(request)

    try:
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"imagen"
    finally:
        response.close()


def test_media_url_sin_barra_final_no_confunde_prefijos(rf, seed_root):
    llamadas = []

    def vista(request):
        llamadas.append(request.path)
        return HttpResponse("vista")

    request = rf.get("/mediax/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    with override_settings(MEDIA_URL="/media"):
        response = MediaMiddleware(vista)(request)

    assert response.status_code == 200
    assert llamadas == ["/mediax/foto.txt"]
