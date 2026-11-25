from django.http import HttpResponse, StreamingHttpResponse
from django.test import override_settings

from vvdemo.middleware import BannerMiddleware


def test_inyecta_html_y_reset(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
                    lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

        assert b'id="id_demo_banner"' in response.content
        assert b"/__demo/reset/" in response.content
        assert response.content.endswith(b"</body></html>")


def test_sin_reset_para_sitio_de_solo_lectura(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_ALLOW_RESET": False}):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

        assert b'id="id_demo_banner"' in response.content
        assert b"/__demo/reset/" not in response.content


def test_ignora_respuestas_no_html(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("Hola", content_type="text/plain"),
        )(rf.get("/"))

        assert response.content == b"Hola"


def test_ignora_respuestas_streaming(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: StreamingHttpResponse(iter([b"<html><body>Hola</body></html>"]), content_type="text/html"),
        )(rf.get("/"))

        assert b"id_demo_banner" not in b"".join(response.streaming_content)


def test_no_inyecta_banner_en_el_reset(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/__demo/reset/"))

        assert b"id_demo_banner" not in response.content
