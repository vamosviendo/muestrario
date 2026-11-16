import pytest

from vvdemo.utils.settings_utils import (
    csrf_origins, env_bool, hosts_from_env, required_env
)


def test_required_env_devuelve_valor(monkeypatch):
    monkeypatch.setenv("DEMO_TEST_ENV", "valor")
    assert required_env("DEMO_TEST_ENV") == "valor"


def test_required_env_falla_si_falta(monkeypatch):
    monkeypatch.delenv("DEMO_TEST_ENV", raising=False)

    with pytest.raises(RuntimeError, match="DEMO_TEST_ENV"):
        required_env("DEMO_TEST_ENV")

def test_required_env_falla_si_esta_vacio(monkeypatch):
    monkeypatch.setenv("DEMO_TEST_ENV", "")

    with pytest.raises(RuntimeError, match="DEMO_TEST_ENV"):
        required_env("DEMO_TEST_ENV")


def test_env_bool_usa_default_si_no_existe(monkeypatch):
    monkeypatch.delenv("DEMO_TEST_BOOL", raising=False)

    assert env_bool("DEMO_TEST_BOOL") is False
    assert env_bool("DEMO_TEST_BOOL", True) is True


@pytest.mark.parametrize("valor", ["1", "true", "TRUE", "yes", " on ", "Yes"])
def test_env_bool_interpreta_valores_verdaderos(monkeypatch, valor):
    monkeypatch.setenv("DEMO_TEST_BOOL", valor)

    assert env_bool("DEMO_TEST_BOOL") is True


@pytest.mark.parametrize("valor", ["0", "false", "FALSE", "no", "off", "", " "])
def test_env_bool_interpreta_valores_falsos(monkeypatch, valor):
    monkeypatch.setenv("DEMO_TEST_BOOL", valor)

    assert env_bool("DEMO_TEST_BOOL", True) is False


def test_hosts_from_env_separa_limpia_e_ignora_vacios(monkeypatch):
    monkeypatch.setenv("DEMO_TEST_HOSTS", " a , b,,c ")

    assert hosts_from_env("DEMO_TEST_HOSTS", "default") == ["a", "b", "c"]


def test_hosts_from_env_usa_default(monkeypatch):
    monkeypatch.delenv("DEMO_TEST_HOSTS", raising=False)

    assert hosts_from_env("DEMO_TEST_HOSTS", "a,b") == ["a", "b"]


def test_csrf_origins_construye_urls_y_filtra_comodines():
    assert csrf_origins(["a.test", "*", "", "b.test"]) == ["https://a.test", "https://b.test"]


def test_csrf_origins_usa_el_scheme_indicado():
    assert csrf_origins(["a.test"], scheme="http") == ["http://a.test"]
