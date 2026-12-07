import pytest
from django.urls import reverse

from catalogo.models import Proyecto
from tests.utils import crear_proyecto


class TestLanding:
    def test_usa_template_landing(self, client):
        response = client.get(reverse("landing"))
        assert response.status_code == 200
        assert response.template_name == ["catalogo/landing.html"]


@pytest.mark.django_db
class TestListaProyectos:
    def test_muestra_los_proyectos(self, client, proyecto):
        response = client.get(reverse("catalogo:lista"))
        assert response.status_code == 200
        assert b"finper" in response.content
        assert list(response.context["proyectos"]) == list(Proyecto.todes())

    def test_incluye_link_de_demo(self, client, settings):
        settings.DEMO_BASE_DOMAIN = ""
        settings.DEMO_PORTS = {"finper": 8004}
        crear_proyecto()
        response = client.get(reverse("catalogo:lista"))
        contenido = response.content.decode()
        assert 'href="http://localhost:8004/"' in contenido
        assert 'target="_blank"' in contenido
        assert 'rel="noopener noreferrer"' in contenido

    def test_ordena_proyectos_por_orden_y_nombre(self, client):
        # Se crean en un orden de inserción distinto al esperado para que el
        # test falle si la vista no ordena.
        crear_proyecto(slug="zeta", nombre="Zeta", orden=2)
        crear_proyecto(slug="alfa-b", nombre="Alfa B", orden=1)
        crear_proyecto(slug="alfa-a", nombre="Alfa A", orden=1)
        crear_proyecto(slug="beta", nombre="Beta", orden=0)

        response = client.get(reverse("catalogo:lista"))

        # "Beta" tiene orden 0; "Alfa A" y "Alfa B" empatan en orden 1 y se
        # desempatan por nombre; "Zeta" tiene orden 2.
        assert [p.nombre for p in response.context["proyectos"]] == [
            "Beta", "Alfa A", "Alfa B", "Zeta",
        ]


@pytest.mark.django_db
class TestDetalleProyecto:
    def test_muestra_el_proyecto(self, client, proyecto):
        response = client.get(proyecto.get_absolute_url())
        assert response.status_code == 200
        assert response.context["proyecto"] == proyecto

    def test_devuelve_404_si_no_existe(self, client):
        response = client.get(reverse("catalogo:detalle", args=["no-existe"]))
        assert response.status_code == 404
