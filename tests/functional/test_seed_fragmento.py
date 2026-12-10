import uuid

import pytest
from selenium.webdriver.common.by import By

from tests.functional.helpers import (
    borrar_post,
    crear_post,
    elemento_por_texto,
    login_seed_admin,
    reset_demo,
    textos,
)

pytestmark = pytest.mark.usefixtures("demo_funcional")


def test_index_muestra_posts_semilla(crear_navegador, fragmento_url):
    navegador = crear_navegador(fragmento_url)
    navegador.ir_a_pag("")

    assert len(
        navegador.encontrar_elementos('[data-testid="post"]', By.CSS_SELECTOR)
    ) >= 3


def test_visitante_puede_crear_post_y_reset_lo_descarta(crear_navegador, fragmento_url):
    visitante = crear_navegador(fragmento_url)
    titulo = f"Test visitante {uuid.uuid4().hex[:8]}"

    crear_post(visitante, titulo)
    assert titulo in textos(
        visitante, '[data-testid="post"] h2 a', By.CSS_SELECTOR
    )

    reset_demo(visitante)
    assert titulo not in textos(
        visitante, '[data-testid="post"] h2 a', By.CSS_SELECTOR
    )


def test_admin_persiste_post_en_el_seed(
    crear_navegador, fragmento_url, fragmento_credenciales_admin, fragmento_admin_tests_habilitados
):
    admin = crear_navegador(fragmento_url)
    visitante = crear_navegador(fragmento_url)
    titulo = f"Test admin {uuid.uuid4().hex[:8]}"

    login_seed_admin(admin, fragmento_credenciales_admin)
    try:
        crear_post(admin, titulo)

        reset_demo(visitante)
        assert titulo in textos(
            visitante, '[data-testid="post"] h2 a', By.CSS_SELECTOR
        )
    finally:
        try:
            admin.ir_a_pag("")
            if elemento_por_texto(
                admin, '[data-testid="post"]', titulo, By.CSS_SELECTOR
            ) is not None:
                borrar_post(admin, titulo)
        except Exception:
            pass

    reset_demo(visitante)
    assert titulo not in textos(
        visitante, '[data-testid="post"] h2 a', By.CSS_SELECTOR
    )
