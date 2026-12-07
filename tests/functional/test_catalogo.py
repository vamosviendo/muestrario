import pytest
from django.core.management import call_command
from selenium.webdriver.common.by import By


@pytest.fixture(autouse=True)
def datos_catalogo(transactional_db, temporary_media_root):
    call_command("seed_catalogo")


def test_lista_muestra_los_tres_proyectos(browser):
    browser.ir_a_pag("/muestrario/")
    proyectos = browser.encontrar_elementos("class_proyecto")
    assert {proyecto.get_attribute("id") for proyecto in proyectos} == {
        "id_proyecto_finper",
        "id_proyecto_wsda",
        "id_proyecto_fragmento",
    }


def test_link_de_demo_abre_en_pestania_nueva(browser):
    browser.ir_a_pag("/muestrario/")
    link = browser.encontrar_elemento("id_link_demo_finper")
    assert link.get_attribute("target") == "_blank"
    assert link.get_attribute("rel") == "noopener noreferrer"
    assert link.get_attribute("href") == "http://localhost:8004/"


def test_navegacion_al_detalle(browser):
    browser.ir_a_pag("/muestrario/")
    browser.encontrar_elemento("id_link_detalle_finper").click()
    browser.assert_url("/muestrario/finper/")
    assert browser.encontrar_elementos("class_captura")


def test_detalle_muestra_captura_con_alt(browser):
    browser.ir_a_pag("/muestrario/finper/")
    captura = browser.encontrar_elemento("class_captura", By.CLASS_NAME)
    imagen = captura.encontrar_elemento("img", By.TAG_NAME)
    assert imagen.get_attribute("alt")
