from django.http import HttpResponse

from vvdemo.middleware import ReadOnlyMiddleware


def test_read_only_solo_permite_metodos_seguros(rf):
    middleware = ReadOnlyMiddleware(lambda req: HttpResponse("ok"))

    response = middleware(rf.post("/"))
    assert response.status_code == 405
    assert response["Allow"] == "GET, HEAD, OPTIONS"

    for method in ("get", "head", "options"):
        assert middleware(getattr(rf, method)("/")).status_code == 200
