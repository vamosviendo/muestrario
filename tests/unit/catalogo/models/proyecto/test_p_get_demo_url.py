import pytest

from tests.utils import crear_proyecto


pytestmark = pytest.mark.django_db


def test_get_demo_url_usa_subdominio_en_produccion(settings):
    settings.DEMO_BASE_DOMAIN = "hernandotejedor.com.ar"
    settings.DEMO_SCHEME = "https"
    proyecto = crear_proyecto()
    assert proyecto.get_demo_url() == "https://finper.hernandotejedor.com.ar"


def test_get_demo_url_usa_puerto_en_desarrollo(settings):
    settings.DEMO_BASE_DOMAIN = ""
    settings.DEMO_PORTS = {"finper": 8004}
    proyecto = crear_proyecto()
    assert proyecto.get_demo_url() == "http://localhost:8004/"

def test_get_demo_url_vacio_si_el_demo_esta_inactivo_en_desarrollo(settings):
    settings.DEMO_BASE_DOMAIN = ""
    settings.DEMO_PORTS = {"finper": 8004}
    proyecto = crear_proyecto(demo_activo=False)
    assert proyecto.get_demo_url() == ""


def test_get_demo_url_vacio_si_el_demo_esta_inactivo_en_produccion(settings):
    settings.DEMO_BASE_DOMAIN = "hernandotejedor.com.ar"
    settings.DEMO_SCHEME = "https"
    proyecto = crear_proyecto(demo_activo=False)
    assert proyecto.get_demo_url() == ""


def test_get_demo_url_vacio_sin_puerto_configurado(settings):
    settings.DEMO_BASE_DOMAIN = ""
    settings.DEMO_PORTS = {}
    proyecto = crear_proyecto()
    assert proyecto.get_demo_url() == ""
