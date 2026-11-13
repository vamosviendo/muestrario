from io import BytesIO

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from selenium.webdriver.firefox.options import Options

from tests.utils import crear_proyecto
from vvdriver.driver import MiFirefox


@pytest.fixture(scope="session")
def live_server_url(live_server):
    return live_server.url


@pytest.fixture(scope="session")
def browser(live_server_url):
    options = Options()
    # options.add_argument("--headless")
    options.add_argument("--width=1280")
    options.add_argument("--height=900")
    driver = MiFirefox(options=options, base_url=live_server_url)
    driver.implicitly_wait(5)
    yield driver
    driver.quit()


@pytest.fixture(autouse=True)
def temporary_media_root(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def proyecto():
    return crear_proyecto()


@pytest.fixture
def imagen_png():
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "red").save(buffer, format="PNG")
    return SimpleUploadedFile("captura.png", buffer.getvalue(), content_type="image/png")
