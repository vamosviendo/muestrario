import uuid

import pytest

from tests.functional.helpers import (
    borrar_movimiento,
    crear_movimiento,
    elemento_por_texto,
    login_seed_admin,
    reset_demo,
    textos,
)

pytestmark = pytest.mark.usefixtures("demo_funcional")


def test_home_muestra_datos_semilla(crear_navegador, finper_url):
    navegador = crear_navegador(finper_url)
    navegador.ir_a_pag("")

    assert navegador.encontrar_elemento("id_link_mon_p")
    assert navegador.encontrar_elemento("id_link_mon_usd")
    assert navegador.encontrar_elementos("class_div_titular")
    assert navegador.encontrar_elementos("class_div_cuenta")
    assert navegador.encontrar_elementos("class_row_mov")


def test_visitante_puede_agregar_movimiento_y_reset_lo_descarta(crear_navegador, finper_url):
    visitante = crear_navegador(finper_url)
    concepto = f"Test visitante {uuid.uuid4().hex[:8]}"

    crear_movimiento(visitante, concepto)
    assert concepto in textos(visitante, "class_link_movimiento")

    reset_demo(visitante)
    assert concepto not in textos(visitante, "class_link_movimiento")


def test_admin_persiste_movimiento_en_el_seed(
    crear_navegador, finper_url, finper_credenciales_admin, finper_admin_tests_habilitados
):
    admin = crear_navegador(finper_url)
    visitante = crear_navegador(finper_url)
    concepto = f"Test admin {uuid.uuid4().hex[:8]}"

    login_seed_admin(admin, finper_credenciales_admin)
    try:
        crear_movimiento(admin, concepto)

        reset_demo(visitante)
        assert concepto in textos(visitante, "class_link_movimiento")
    finally:
        try:
            admin.ir_a_pag("")
            if elemento_por_texto(admin, "class_row_mov", concepto) is not None:
                borrar_movimiento(admin, concepto)
        except Exception:
            pass

    reset_demo(visitante)
    assert concepto not in textos(visitante, "class_link_movimiento")
