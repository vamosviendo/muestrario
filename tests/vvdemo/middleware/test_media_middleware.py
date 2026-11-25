from types import SimpleNamespace

import pytest
from django.http import HttpResponse

from vvdemo.middleware import MediaMiddleware


def testsirve_archivos_del_slot(rf, seed_root):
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
