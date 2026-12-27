import pytest

from tests.utils import crear_proyecto


@pytest.fixture(scope="session")
def live_server_url(live_server):
    return live_server.url


@pytest.fixture(autouse=True)
def temporary_media_root(tmp_path, settings):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def proyecto():
    return crear_proyecto()
