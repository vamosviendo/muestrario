import os

import pytest

from tests.functional.helpers import login_seed_admin, logout_seed_admin

pytestmark = pytest.mark.usefixtures("demo_funcional")


def _url_demo(nombre):
    defaults = {
        "finper": "http://localhost:8004",
        "fragmento": "http://localhost:8005",
    }
    return os.environ.get(
        f"{nombre.upper()}_BASE_URL", defaults[nombre]
    ).rstrip("/")


@pytest.mark.parametrize("demo", ["finper", "fragmento"])
def test_login_admin_muestra_banner_y_logout(
    crear_navegador, demo, credenciales_admin
):
    navegador = crear_navegador(_url_demo(demo))

    login_seed_admin(navegador, credenciales_admin)
    assert navegador.encontrar_elemento("id_demo_admin_banner")

    logout_seed_admin(navegador)


@pytest.mark.parametrize("demo", ["finper", "fragmento"])
def test_login_invalido_no_autentica(
    crear_navegador, demo, credenciales_admin
):
    navegador = crear_navegador(_url_demo(demo))

    navegador.ir_a_pag("/__seed/login/")
    navegador.completar_form(
        username=credenciales_admin["username"],
        password="contraseña-incorrecta",
    )

    assert navegador.encontrar_elemento("id_error_login")
    navegador.no_encontrar_elemento("id_link_seed_logout")
