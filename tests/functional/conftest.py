"""Fixtures para tests funcionales Selenium contra demos locales o staging.

Los tests de demos se saltan salvo DEMO_FUNCTIONAL=1. Los que mutan el seed
requieren además DEMO_ADMIN_TESTS=1 y credenciales de administrador, salvo en
modo local, donde el seed es descartable.

Si no se define <DEMO>_BASE_URL, el fixture levanta un servidor local del demo
con un seed temporal. Si se define, se usa ese servidor externo (staging).

Para correr contra compose local por HTTP usar DEMO_COOKIE_SECURE=false.
Contra staging HTTPS dejar DEMO_COOKIE_SECURE=true.
"""
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from selenium.webdriver.firefox.options import Options

from vvdriver.driver import MiFirefox


RAIZ = Path(__file__).resolve().parents[2]
SRC = RAIZ / "src"
FUNCTIONAL = Path(__file__).resolve().parent

DEMOS = {
    "finper": {
        "settings": "demo_settings_finper",
        "source": SRC / "finper" / "src",
        "seed": "seed_finper",
    },
    "fragmento": {
        "settings": "demo_settings_fragmento",
        "source": SRC / "fragmento" / "src",
        "seed": "seed_fragmento",
    },
}


def _puerto_libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _esperar_servidor(url, proceso, log_path, timeout=30):
    fin = time.monotonic() + timeout
    while time.monotonic() < fin:
        if proceso.poll() is not None:
            raise RuntimeError(
                f"El servidor {url} terminó antes de estar listo.\n"
                f"{log_path.read_text(encoding='utf-8')}"
            )
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except urllib.error.HTTPError as exc:
            if exc.code < 500:
                return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(0.2)
    raise RuntimeError(
        f"El servidor {url} no respondió en {timeout}s.\n"
        f"{log_path.read_text(encoding='utf-8')}"
    )


class DemoManager:
    def __init__(self, tmp_path_factory):
        self._tmp_path_factory = tmp_path_factory
        self._urls = {}
        self._procesos = []

    def es_local(self, nombre):
        return not os.environ.get(f"{nombre.upper()}_BASE_URL")

    def credenciales(self, nombre):
        if self.es_local(nombre):
            return {
                "username": os.environ.get("SEED_ADMIN_USERNAME", "admin"),
                "password": os.environ.get("SEED_ADMIN_PASSWORD", "demo-admin-pass"),
                "email": os.environ.get("SEED_ADMIN_EMAIL", "admin@example.test"),
            }

        username = os.environ.get("DEMO_ADMIN_USERNAME") or os.environ.get(
            "SEED_ADMIN_USERNAME"
        )
        password = os.environ.get("DEMO_ADMIN_PASSWORD") or os.environ.get(
            "SEED_ADMIN_PASSWORD"
        )
        if not username or not password:
            pytest.skip(
                "Definir DEMO_ADMIN_USERNAME/PASSWORD o SEED_ADMIN_USERNAME/PASSWORD"
            )
        return {
            "username": username,
            "password": password,
            "email": os.environ.get("DEMO_ADMIN_EMAIL")
            or os.environ.get("SEED_ADMIN_EMAIL", ""),
        }

    def admin_tests_habilitados(self, nombre):
        if self.es_local(nombre):
            return True
        if os.environ.get("DEMO_ADMIN_TESTS") != "1":
            pytest.skip("Definir DEMO_ADMIN_TESTS=1 para tests que mutan el seed")
        return True

    def url(self, nombre):
        if nombre not in self._urls:
            externo = os.environ.get(f"{nombre.upper()}_BASE_URL")
            self._urls[nombre] = (
                externo.rstrip("/") if externo else self._levantar(nombre)
            )
        return self._urls[nombre]

    def cerrar(self):
        for proceso, log in self._procesos:
            if proceso.poll() is None:
                proceso.terminate()
                try:
                    proceso.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proceso.kill()
                    proceso.wait(timeout=5)
            log.close()
        self._procesos.clear()

    def _levantar(self, nombre):
        demo = DEMOS[nombre]
        data_dir = self._tmp_path_factory.mktemp(f"demo-{nombre}-")
        (data_dir / "seed" / "media").mkdir(parents=True)
        (data_dir / "slots").mkdir(parents=True)

        puerto = _puerto_libre()
        env = self._env(nombre, data_dir, self.credenciales(nombre))

        self._ejecutar(env, "migrate", "--noinput")
        self._ejecutar(env, demo["seed"])
        self._ajustar_site(nombre, env, puerto)

        log_path = data_dir / "server.log"
        log = log_path.open("w", encoding="utf-8")
        proceso = subprocess.Popen(
            [
                sys.executable,
                str(SRC / "manage.py"),
                "runserver",
                "--noreload",
                f"127.0.0.1:{puerto}",
            ],
            cwd=RAIZ,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        self._procesos.append((proceso, log))

        url = f"http://127.0.0.1:{puerto}"
        try:
            _esperar_servidor(url, proceso, log_path)
        except Exception:
            self.cerrar()
            raise
        return url

    def _env(self, nombre, data_dir, credenciales):
        demo = DEMOS[nombre]
        env = os.environ.copy()
        env.update(
            {
                "DJANGO_SETTINGS_MODULE": demo["settings"],
                "DJANGO_SECRET_KEY": os.environ.get(
                    "DJANGO_SECRET_KEY", "test-secret-key"
                ),
                "DJANGO_ALLOWED_HOSTS": "localhost,127.0.0.1",
                "DEMO_COOKIE_SECURE": "false",
                "DEMO_SEED_DB": str(data_dir / "seed" / "db.sqlite3"),
                "DEMO_SEED_MEDIA": str(data_dir / "seed" / "media"),
                "DEMO_SLOTS_ROOT": str(data_dir / "slots"),
                "SEED_ADMIN_USERNAME": credenciales["username"],
                "SEED_ADMIN_PASSWORD": credenciales["password"],
                "SEED_ADMIN_EMAIL": credenciales["email"],
                "PYTHONPATH": os.pathsep.join(
                    ruta
                    for ruta in (
                        str(RAIZ),
                        str(SRC),
                        str(FUNCTIONAL),
                        str(demo["source"]),
                        os.environ.get("PYTHONPATH", ""),
                    )
                    if ruta
                ),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
        return env

    def _ejecutar(self, env, *args):
        resultado = subprocess.run(
            [sys.executable, str(SRC / "manage.py"), *args],
            cwd=RAIZ,
            env=env,
            capture_output=True,
            text=True,
        )
        if resultado.returncode != 0:
            raise RuntimeError(
                f"Falló manage.py {' '.join(args)}:\n"
                f"{resultado.stdout}\n{resultado.stderr}"
            )

    def _ajustar_site(self, nombre, env, puerto):
        if nombre != "fragmento":
            return
        codigo = (
            "from wagtail.models import Site; "
            "site = Site.objects.get(is_default_site=True); "
            "site.hostname = '127.0.0.1'; "
            f"site.port = {puerto}; "
            "site.save()"
        )
        self._ejecutar(env, "shell", "-c", codigo)


@pytest.fixture(scope="session")
def browser(live_server_url):
    options = Options()
    options.add_argument("--width=1280")
    options.add_argument("--height=900")
    sin_display = sys.platform.startswith("linux") and not os.environ.get("DISPLAY")
    if os.environ.get("SELENIUM_HEADLESS") == "1" or sin_display:
        options.add_argument("--headless")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
    driver = MiFirefox(options=options, base_url=live_server_url)
    driver.implicitly_wait(5)
    yield driver
    driver.quit()


@pytest.fixture(scope="session")
def demo_manager(tmp_path_factory):
    manager = DemoManager(tmp_path_factory)
    yield manager
    manager.cerrar()


@pytest.fixture
def finper_url(demo_manager, demo_funcional):
    return demo_manager.url("finper")


@pytest.fixture
def fragmento_url(demo_manager, demo_funcional):
    return demo_manager.url("fragmento")


@pytest.fixture
def finper_credenciales_admin(demo_manager, demo_funcional):
    return demo_manager.credenciales("finper")


@pytest.fixture
def fragmento_credenciales_admin(demo_manager, demo_funcional):
    return demo_manager.credenciales("fragmento")


@pytest.fixture
def finper_admin_tests_habilitados(demo_manager, demo_funcional):
    return demo_manager.admin_tests_habilitados("finper")


@pytest.fixture
def fragmento_admin_tests_habilitados(demo_manager, demo_funcional):
    return demo_manager.admin_tests_habilitados("fragmento")


@pytest.fixture
def demo_funcional():
    if os.environ.get("DEMO_FUNCTIONAL") != "1":
        pytest.skip("Definir DEMO_FUNCTIONAL=1 para ejecutar tests de demos")
    return True


@pytest.fixture
def crear_navegador():
    drivers = []

    def _crear(base_url):
        options = Options()
        options.add_argument("--width=1280")
        options.add_argument("--height=900")
        sin_display = sys.platform.startswith("linux") and not os.environ.get("DISPLAY")
        if os.environ.get("SELENIUM_HEADLESS") == "1" or sin_display:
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
