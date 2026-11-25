from types import SimpleNamespace

from django.http import HttpResponse

from vvdemo.middleware import MediaMiddleware


def test_media_sirve_archivos_del_slot(rf, seed_root):
    request = rf.get("/media/foto.txt")
    request.demo_slot = SimpleNamespace(media_path=seed_root / "media")

    response = MediaMiddleware(lambda req: HttpResponse("no"))(request)
    try:
        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"imagen"
    finally:
        response.close()
