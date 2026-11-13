from django.core.exceptions import ValidationError
from django.urls import reverse
import pytest

from catalogo.models import Feature, Proyecto
from tests.utils import crear_proyecto


@pytest.mark.django_db
class TestProyecto:
    def test_get_absolute_url_devuelve_url_de_detalle_con_slug(self, proyecto):
        assert proyecto.get_absolute_url() == reverse("catalogo:detalle", args=[proyecto.slug])

    def test_get_demo_url_usa_subdominio_en_produccion(self, settings):
        settings.DEMO_BASE_DOMAIN = "hernandotejedor.com.ar"
        settings.DEMO_SCHEME = "https"
        proyecto = crear_proyecto()
        assert proyecto.get_demo_url() == "https://finper.hernandotejedor.com.ar"

    def test_get_demo_url_usa_puerto_en_desarrollo(self, settings):
        settings.DEMO_BASE_DOMAIN = ""
        settings.DEMO_PORTS = {"finper": 8004}
        proyecto = crear_proyecto()
        assert proyecto.get_demo_url() == "http://localhost:8004/"

    def test_get_demo_url_vacio_si_el_demo_esta_inactivo_en_desarrollo(self, settings):
        settings.DEMO_BASE_DOMAIN = ""
        settings.DEMO_PORTS = {"finper": 8004}
        proyecto = crear_proyecto(demo_activo=False)
        assert proyecto.get_demo_url() == ""

    def test_get_demo_url_vacio_si_el_demo_esta_inactivo_en_produccion(self, settings):
        settings.DEMO_BASE_DOMAIN = "hernandotejedor.com.ar"
        settings.DEMO_SCHEME = "https"
        proyecto = crear_proyecto(demo_activo=False)
        assert proyecto.get_demo_url() == ""

    def test_get_demo_url_vacio_sin_puerto_configurado(self, settings):
        settings.DEMO_BASE_DOMAIN = ""
        settings.DEMO_PORTS = {}
        proyecto = crear_proyecto()
        assert proyecto.get_demo_url() == ""

    def test_se_ordena_por_orden_y_nombre(self):
        tercero = crear_proyecto("tercero", orden=2)
        primero = crear_proyecto("primero", orden=1)
        segundo = crear_proyecto("segundo", orden=1)
        assert list(Proyecto.todes()) == [primero, segundo, tercero]

    def test_slug_unico(self, proyecto):
        with pytest.raises(ValidationError):
            crear_proyecto(nombre="otro")
