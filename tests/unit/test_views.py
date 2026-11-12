import pytest
from django.urls import reverse

from catalogo.models import Proyecto
from tests.utils import crear_proyecto


@pytest.mark.django_db
class TestListaProyectos:
    def test_muestra_los_proyectos(self, client, proyecto):
        response = client.get(reverse("catalogo:lista"))
        assert response.status_code == 200
        assert b"finper" in response.content
        assert list(response.context["proyectos"]) == list(Proyecto.todes())

    def test_incluye_link_de_demo(self, client, settings, request):
        settings.DEMO_BASE_DOMAIN = ""
        settings.DEMO_PORTS = {"finper": 8004}
        crear_proyecto()
        response = client.get(reverse("catalogo:lista"))
        contenido = response.content.decode()
        assert 'href="http://localhost:8004/"' in contenido
        assert 'target="_blank"' in contenido
        assert 'rel="noopener noreferrer"' in contenido
