def test_muestra_link_a_muestrario(browser):
    browser.ir_a_pag()
    browser.encontrar_elemento("id_link_muestrario").click()
    browser.assert_url("/muestrario/")
