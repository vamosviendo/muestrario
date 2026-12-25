import sqlite3

import pytest
from django.contrib.auth import get_user_model

from vvdemo.slots import SlotManager


User = get_user_model()


@pytest.fixture
def admin(db):
    return User.objects.create_superuser(
        username="admin",
        email="admin@example.test",
        password="clave-demo",
    )


@pytest.fixture
def sid():
    return "a" * 32


@pytest.fixture
def seed_root(tmp_path):
    root = tmp_path / "seed"
    root.mkdir()
    db_path = root / "db.sqlite3"
    with sqlite3.connect(db_path) as conn:
        conn.execute("CREATE TABLE demo (valor TEXT)")
        conn.execute("INSERT INTO demo VALUES ('seed')")
    media_path = root / "media"
    media_path.mkdir()
    (media_path / "foto.txt").write_text("imagen", encoding="utf-8")
    return root


@pytest.fixture
def slots_root(tmp_path):
    return tmp_path / "slots"


@pytest.fixture
def crear_manager(seed_root, slots_root):
    def _crear(**kwargs):
        datos = {
            "root": slots_root,
            "seed_db": seed_root / "db.sqlite3",
            "seed_media": seed_root / "media",
            "ttl": 1800,
            "max_slots": 20,
        }
        datos.update(kwargs)
        return SlotManager(**datos)

    return _crear


@pytest.fixture
def manager(crear_manager):
    return crear_manager()


@pytest.fixture
def reloj(monkeypatch):
    from vvdemo import slots

    ahora = {"valor": 1000.0}
    monkeypatch.setattr(slots.time, "time", lambda: ahora["valor"])
    return ahora
