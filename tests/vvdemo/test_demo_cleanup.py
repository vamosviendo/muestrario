import pytest
from django.core.management import call_command
from django.test import override_settings

from vvdemo.slots import SlotManager


@pytest.fixture
def demo_settings(seed_root, slots_root):
    return {
        "DEMO_SLOTS_ROOT": slots_root,
        "DEMO_SEED_DB": seed_root / "db.sqlite3",
        "DEMO_SEED_MEDIA": seed_root / "media",
        "DEMO_TTL_SECONDS": 10,
        "DEMO_MAX_SLOTS": 20,
    }


def test_demo_cleanup_elimina_slots_expirados(demo_settings, monkeypatch, capsys):
    from vvdemo import slots

    manager = SlotManager(
        root=demo_settings["DEMO_SLOTS_ROOT"],
        seed_db=demo_settings["DEMO_SEED_DB"],
        seed_media=demo_settings["DEMO_SEED_MEDIA"],
        ttl=demo_settings["DEMO_TTL_SECONDS"],
        max_slots=demo_settings["DEMO_MAX_SLOTS"],
    )
    monkeypatch.setattr(slots.time, "time", lambda: 1000.0)
    with manager.acquire("a" * 32):
        pass

    monkeypatch.setattr(slots.time, "time", lambda: 1011.0)
    with override_settings(**demo_settings):
        call_command("demo_cleanup")

    assert not (demo_settings["DEMO_SLOTS_ROOT"] / ("a" * 32)).exists()
    assert "1" in capsys.readouterr().out


def test_demo_cleanup_sin_slots(demo_settings, capsys):
    with override_settings(**demo_settings):
        call_command("demo_cleanup")

    assert "0" in capsys.readouterr().out
