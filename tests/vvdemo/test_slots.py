import json
import sqlite3
import stat
from pathlib import PosixPath

import pytest

from vvdemo.slots import SidInvalido, SlotManager, SlotNoDisponible


def test_manager_usa_valores_por_defecto(seed_root, slots_root):
    manager = SlotManager(
        root=slots_root,
        seed_db=seed_root / "db.sqlite3",
        seed_media=seed_root / "media",
    )

    assert manager.root == slots_root
    assert manager.seed_db == seed_root / "db.sqlite3"
    assert manager.seed_media == seed_root / "media"
    assert manager.ttl == 1800
    assert manager.max_slots == 20
    assert manager.locks_dir == slots_root / ".locks"


def test_guarda_valores_con_el_tipo_apropiado(seed_root, slots_root):
    seed_root = str(seed_root)
    slots_root = str(slots_root)
    manager = SlotManager(
        root=slots_root,
        seed_db=f"{seed_root}/db.sqlite3",
        seed_media=f"{seed_root}/media",
        ttl="1500",
        max_slots="15",
    )

    for value in (manager.root, manager.seed_db, manager.seed_media, manager.locks_dir):
        assert type(value) is PosixPath, f"Valor {value} no es de tipo Path sino de {type(value)}"

    for value in (manager.ttl, manager.max_slots):
        assert type(value) is int, f"Valor {value} no es de tipo int sino de {type(value)}"


def test_slot_expone_todas_las_rutas(manager, sid, slots_root):
    with manager.acquire(sid) as slot:
        assert slot.root == slots_root
        assert slot.path == slots_root / sid
        assert slot.db_path == slot.path / "db.sqlite3"
        assert slot.media_path == slot.path / "media"
        assert slot.meta_path == slot.path / "meta.json"
