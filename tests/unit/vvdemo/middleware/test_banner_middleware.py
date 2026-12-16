from django.http import HttpResponse, HttpResponseBase, StreamingHttpResponse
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


def test_escapa_el_texto_del_banner(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_BANNER_TEXT": "<script>alert(1)</script>"}):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

    assert b"<script>" not in response.content
    assert b"&lt;script&gt;" in response.content


def test_usa_el_texto_configurado(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_BANNER_TEXT": "Texto configurado"}):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

    assert b"Texto configurado" in response.content


def test_si_reset_url_esta_vacio_muestra_banner_sin_link(rf, demo_settings):
    with override_settings(**{**demo_settings, "DEMO_RESET_PATH": ""}):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

    assert b"id_demo_banner" in response.content
    assert b"Reiniciar demo" not in response.content


def test_ignora_respuestas_no_200(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", status=500, content_type="text/html"),
        )(rf.get("/"))

    assert b"id_demo_banner" not in response.content


def test_ignora_respuestas_con_content_encoding(rf, demo_settings):
    def get_response(request):
        response = HttpResponse("<html><body>Hola</body></html>", content_type="text/html")
        response["Content-Encoding"] = "gzip"
        return response

    with override_settings(**demo_settings):
        response = BannerMiddleware(get_response)(rf.get("/"))

    assert b"id_demo_banner" not in response.content


def test_banner_no_duplica_si_ya_existe(rf, demo_settings):
    html = '<html><body><div id="id_demo_banner">x</div></body></html>'

    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse(html, content_type="text/html"),
        )(rf.get("/"))

    assert response.content.count(b'id="id_demo_banner"') == 1


def test_agrega_banner_al_final_si_no_hay_body(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<div>Hola</div>", content_type="text/html"),
        )(rf.get("/"))

    assert response.content.startswith(b"<div>Hola</div>")
    assert response.content.index(b"id_demo_banner") > len(b"<div>Hola</div>")


def test_actualiza_content_length(rf, demo_settings):
    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse("<html><body>Hola</body></html>", content_type="text/html"),
        )(rf.get("/"))

    assert int(response["Content-Length"]) == len(response.content)


def test_ignora_respuestas_sin_content(rf, demo_settings):
    response = HttpResponseBase(content_type="text/html")

    with override_settings(**demo_settings):
        resultado = BannerMiddleware(lambda req: response)(rf.get("/"))

    assert resultado is response
    assert not hasattr(resultado, "content")


def test_admin_seed_muestra_banner_y_logout(rf, demo_settings):
    request = rf.get("/")
    request.demo_seed_admin = True

    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse(
                "<html><body>Hola</body></html>",
                content_type="text/html",
            ),
        )(request)

    assert b'id="id_demo_banner"' in response.content
    assert b'id="id_demo_admin_banner"' in response.content
    assert b'id="id_link_seed_logout"' in response.content


def test_visitante_no_ve_logout_de_admin(rf, demo_settings):
    request = rf.get("/")
    request.demo_seed_admin = False

    with override_settings(**demo_settings):
        response = BannerMiddleware(
            lambda req: HttpResponse(
                "<html><body>Hola</body></html>",
                content_type="text/html",
            ),
        )(request)

    assert b'id="id_demo_admin_banner"' not in response.content
    assert b'id="id_link_seed_logout"' not in response.content
