"""Fixtures para tests funcionales Selenium contra demos locales o staging.

Los tests de demos se saltan salvo DEMO_FUNCTIONAL=1. Los que mutan el seed
requieren además DEMO_ADMIN_TESTS=1 y credenciales de administrador.

No usan la base de datos local ni call_command: sólo manejan navegadores
contra las URLs configuradas por entorno.

Para correr contra compose local por HTTP usar DEMO_COOKIE_SECURE=false.
Contra staging HTTPS dejar DEMO_COOKIE_SECURE=true.
"""
import os

import pytest
from selenium.webdriver.firefox.options import Options

from vvdriver.driver import MiFirefox


def _url(nombre, default):
    return os.environ.get(nombre, default).rstrip("/")


@pytest.fixture
def finper_url():
    return _url("FINPER_BASE_URL", "http://localhost:8004")


@pytest.fixture
def fragmento_url():
    return _url("FRAGMENTO_BASE_URL", "http://localhost:8005")


@pytest.fixture
def demo_funcional():
    if os.environ.get("DEMO_FUNCTIONAL") != "1":
        pytest.skip("Definir DEMO_FUNCTIONAL=1 para ejecutar tests de demos")
    return True


@pytest.fixture
def admin_tests_habilitados():
    if os.environ.get("DEMO_ADMIN_TESTS") != "1":
        pytest.skip("Definir DEMO_ADMIN_TESTS=1 para tests que mutan el seed")
    return True


@pytest.fixture
def credenciales_admin():
    username = os.environ.get("DEMO_ADMIN_USERNAME") or os.environ.get("SEED_ADMIN_USERNAME")
    password = os.environ.get("DEMO_ADMIN_PASSWORD") or os.environ.get("SEED_ADMIN_PASSWORD")
    if not username or not password:
        pytest.skip("Definir DEMO_ADMIN_USERNAME/PASSWORD o SEED_ADMIN_USERNAME/PASSWORD")
    return {"username": username, "password": password}


@pytest.fixture
def crear_navegador():
    drivers = []

    def _crear(base_url):
        options = Options()
        options.add_argument("--width=1280")
        options.add_argument("--height=900")
        if os.environ.get("SELENIUM_HEADLESS") == "1":
            options.add_argument("--headless")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
        driver = MiFirefox(options=options, base_url=base_url.rstrip("/"))
        driver.implicitly_wait(5)
        drivers.append(driver)
        return driver

    yield _crear
    for driver in drivers:
        driver.quit()
