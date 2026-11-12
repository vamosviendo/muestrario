import pytest
from django.urls import reverse

from catalogo.models import Proyecto


@pytest.fixture
def proyecto(slug="finper", **kwargs):
    datos = {
        "nombre": slug.title(),
        "slug": slug,
        "resumen": f"Resumen de {slug}",
    }
    datos.update(kwargs)
    return Proyecto.crear(**datos)


@pytest.mark.django_db
class TestListaProyectos:
    def test_muestra_los_proyectos(self, client, proyecto):
        response = client.get(reverse("catalogo:lista"))
        assert response.status_code == 200
        assert b"finper" in response.content
        assert list(response.context["proyectos"]) == list(Proyecto.todes())
