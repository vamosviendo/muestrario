from datetime import date

from selenium.webdriver.common.by import By


def textos(navegador, selector, criterio=By.CLASS_NAME):
    return [
        elemento.text.strip()
        for elemento in navegador.encontrar_elementos(selector, criterio, fail=False)
        if elemento.text.strip()
    ]


def elemento_por_texto(navegador, selector, texto, criterio=By.CLASS_NAME):
    for elemento in navegador.encontrar_elementos(selector, criterio, fail=False):
        if texto in elemento.text:
            return elemento
    return None


def login_seed_admin(navegador, credenciales):
    navegador.ir_a_pag("/__seed/login/")
    navegador.completar_form(
        username=credenciales["username"],
        password=credenciales["password"],
    )
    navegador.encontrar_elemento("id_link_seed_logout")


def logout_seed_admin(navegador):
    navegador.encontrar_elemento("id_link_seed_logout").click()
    navegador.no_encontrar_elemento("id_link_seed_logout")


def reset_demo(navegador):
    navegador.ir_a_pag("/__demo/reset/")
    navegador.assert_url("/")


def crear_movimiento(navegador, concepto, importe="123.45"):
    navegador.ir_a_pag("")
    navegador.encontrar_elemento("id_link_mov_nuevo").click()

    form = navegador.encontrar_elemento("id_form_movimiento")
    select_entrada = form.encontrar_elemento("id_cta_entrada")
    nombres = [
        opcion.text.strip()
        for opcion in select_entrada.encontrar_elementos("option", By.TAG_NAME)
        if opcion.text.strip() and opcion.get_attribute("value")
    ]
    assert len(nombres) >= 2, "El seed debe tener al menos dos cuentas interactivas"

    navegador.completar_form(
        fecha=date.today(),
        concepto=concepto,
        detalle="Movimiento creado por test funcional",
        importe=importe,
        cta_entrada=nombres[0],
        cta_salida=nombres[1],
    )
    navegador.assert_url("/")
    assert concepto in textos(navegador, "class_link_movimiento")


def borrar_movimiento(navegador, concepto):
    navegador.ir_a_pag("")
    fila = elemento_por_texto(navegador, "class_row_mov", concepto)
    if fila is None:
        return False

    fila.encontrar_elemento("class_link_elim_mov", By.CLASS_NAME).click()
    navegador.pulsar("id_btn_confirm")
    navegador.assert_url("/")
    return concepto not in textos(navegador, "class_link_movimiento")


def crear_post(navegador, titulo):
    navegador.ir_a_pag("")
    navegador.completar("id_title", titulo)
    navegador.completar("id_date", date.today().isoformat())
    navegador.completar("id_intro", "Resumen creado por test funcional")
    _completar_body(navegador, "Texto creado por test funcional")
    navegador.completar("id_tags", "test, funcional")
    boton = navegador.encontrar_elemento(
        'form[action="/posts/new/"] button[type="submit"]', By.CSS_SELECTOR
    )
    navegador.execute_script(
        "arguments[0].scrollIntoView({block: 'center', inline: 'nearest'});",
        boton,
    )
    boton.click()

    navegador.assert_url("/")
    assert titulo in textos(
        navegador, '[data-testid="post"] h2 a', By.CSS_SELECTOR
    )


def _completar_body(navegador, texto):
    navegador.execute_script(
        "var el = document.getElementById('id_body');"
        "if (!el) { return; }"
        "el.value = arguments[0];"
        "if (window.tinymce) {"
        "  var ed = window.tinymce.get('id_body');"
        "  if (ed) { ed.setContent(arguments[0]); window.tinymce.triggerSave(); }"
        "}",
        f"<p>{texto}</p>",
    )


def borrar_post(navegador, titulo):
    navegador.ir_a_pag("")
    fila = elemento_por_texto(
        navegador, '[data-testid="post"]', titulo, By.CSS_SELECTOR
    )
    if fila is None:
        return False

    fila.encontrar_elemento("Borrar", By.LINK_TEXT).click()
    navegador.encontrar_elemento('button[type="submit"]', By.CSS_SELECTOR).click()
    navegador.assert_url("/")
    return titulo not in textos(
        navegador, '[data-testid="post"] h2 a', By.CSS_SELECTOR
    )
