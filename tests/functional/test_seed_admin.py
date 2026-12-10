import pytest

from tests.functional.helpers import login_seed_admin, logout_seed_admin

pytestmark = pytest.mark.usefixtures("demo_funcional")


@pytest.fixture
def demo_url(request, demo):
    return request.getfixturevalue(f"{demo}_url")


@pytest.fixture
def demo_admin(request, demo):
    return request.getfixturevalue(f"{demo}_credenciales_admin")


@pytest.mark.parametrize("demo", ["finper", "fragmento"])
def test_login_admin_muestra_banner_y_logout(crear_navegador, demo_url, demo_admin):
    navegador = crear_navegador(demo_url)

    login_seed_admin(navegador, demo_admin)
    assert navegador.encontrar_elemento("id_demo_admin_banner")

    logout_seed_admin(navegador)


@pytest.mark.parametrize("demo", ["finper", "fragmento"])
def test_login_invalido_no_autentica(crear_navegador, demo_url, demo_admin):
    navegador = crear_navegador(demo_url)

    navegador.ir_a_pag("/__seed/login/")
    navegador.completar_form(
        username=demo_admin["username"],
        password="no-es-la-clave",
    )

    assert navegador.encontrar_elemento("id_error_login")
    navegador.no_encontrar_elemento("id_link_seed_logout")