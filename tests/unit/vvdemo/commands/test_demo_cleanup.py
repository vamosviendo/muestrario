import pytest
from django.core.management import call_command
from django.test import override_settings


@pytest.fixture
def demo_settings(seed_root, slots_root):
    return {
        "DEMO_SLOTS_ROOT": slots_root,
        "DEMO_SEED_DB": seed_root / "db.sqlite3",
        "DEMO_SEED_MEDIA": seed_root / "media",
        "DEMO_TTL_SECONDS": 10,
        "DEMO_MAX_SLOTS": 20,
    }


@pytest.fixture
def demo_manager(crear_manager, demo_settings):
    return crear_manager(
        ttl=demo_settings["DEMO_TTL_SECONDS"],
        max_slots=demo_settings["DEMO_MAX_SLOTS"],
    )


def ejecutar_cleanup(demo_settings, capsys):
    with override_settings(**demo_settings):
        call_command("demo_cleanup")
    return capsys.readouterr().out.strip()


@pytest.mark.parametrize(
    "eliminados",
    [[], ["a" * 32], ["a" * 32, "b" * 32]],
    ids=["ninguno", "uno", "varios"],
)
def test_invoca_cleanup_de_slots_manager_e_informa_cantidad(mocker, capsys, eliminados):
    manager = mocker.Mock()
    manager.cleanup.return_value = eliminados
    mock_get_slot_manager = mocker.patch(
        "vvdemo.management.commands.demo_cleanup.get_slot_manager",
        return_value=manager,
    )

    call_command("demo_cleanup")

    mock_get_slot_manager.assert_called_once_with()
    manager.cleanup.assert_called_once_with()
    assert capsys.readouterr().out.strip() == f"Slots eliminados: {len(eliminados)}"


def test_demo_cleanup_elimina_slots_expirados(
        demo_manager, demo_settings, sid, reloj, capsys):
    with demo_manager.acquire(sid):
        pass

    reloj["valor"] = 1011.0
    salida = ejecutar_cleanup(demo_settings, capsys)

    assert not (demo_settings["DEMO_SLOTS_ROOT"] / sid).exists()
    assert salida == "Slots eliminados: 1"
