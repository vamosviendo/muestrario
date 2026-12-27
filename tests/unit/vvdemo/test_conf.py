from contextlib import contextmanager

import pytest
from django.test import override_settings

from vvdemo import conf as conf_module
from vvdemo.conf import get_slot_manager


def test_get_slot_manager_usa_settings(tmp_path):
    with override_settings(
        DEMO_SLOTS_ROOT=tmp_path / "slots",
        DEMO_SEED_DB=tmp_path / "seed.sqlite3",
        DEMO_SEED_MEDIA=tmp_path / "media",
        DEMO_TTL_SECONDS=123,
        DEMO_MAX_SLOTS=7,
    ):
        manager = get_slot_manager()

    assert manager.root == tmp_path / "slots"
    assert manager.seed_db == tmp_path / "seed.sqlite3"
    assert manager.seed_media == tmp_path / "media"
    assert manager.ttl == 123
    assert manager.max_slots == 7
    assert manager.locks_dir == tmp_path / "slots" / ".locks"


# NUEVO: bloquear usa el archivo de la DB de la conexión actual
def test_bloqueo_seed_actual_bloquea_la_base_de_la_conexion(tmp_path, monkeypatch):
    seed_db = tmp_path / "db.sqlite3"
    eventos = []

    @contextmanager
    def bloqueo_falso(db):
        eventos.append(("bloquea", db))
        yield
        eventos.append(("libera", db))

    monkeypatch.setattr(conf_module, "bloqueo_seed", bloqueo_falso)
    monkeypatch.setitem(conf_module.connection.settings_dict, "NAME", str(seed_db))

    with conf_module.bloqueo_seed_actual():
        eventos.append("dentro")

    assert eventos == [
        ("bloquea", seed_db),
        "dentro",
        ("libera", seed_db),
    ]


# NUEVO: las bases SQLite en memoria o URI no tienen archivo que bloquear
@pytest.mark.parametrize(
    "nombre",
    [None, "", ":memory:", "file:memorydb_default?mode=memory&cache=shared"],
)
def test_bloqueo_seed_actual_no_bloquea_bases_sin_archivo(nombre, monkeypatch):
    llamados = []

    @contextmanager
    def bloqueo_espia(db):
        llamados.append(db)
        yield

    monkeypatch.setattr(conf_module, "bloqueo_seed", bloqueo_espia)
    monkeypatch.setitem(conf_module.connection.settings_dict, "NAME", nombre)

    with conf_module.bloqueo_seed_actual():
        pass

    assert llamados == []
