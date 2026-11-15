import json
import sqlite3

import pytest

from vvdemo.slots import SidInvalido, SlotNoDisponible


def test_acquire_crea_slot_y_copia_seed(manager, sid, slots_root):
    with manager.acquire(sid) as slot:
        assert slot.sid == sid
        assert slot.path == slots_root / sid
        assert slot.db_path.exists()
        assert slot.media_path.joinpath("foto.txt").read_text(encoding="utf-8") == "imagen"

        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)

        meta = json.loads(slot.meta_path.read_text(encoding="utf-8"))
        assert meta["sid"] == sid
        assert slot.created_at == meta["created_at"]
        assert slot.last_seen == meta["last_seen"]


def test_acquire_reutiliza_el_slot_y_actualiza_last_seen(manager, sid, reloj):
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0
        assert slot.last_seen == 1000.0
        with sqlite3.connect(slot.db_path) as conn:
            conn.execute("UPDATE demo SET valor = 'modificado'")

    reloj["valor"] = 1100.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0
        assert slot.last_seen == 1100.0
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("modificado",)


def test_acquire_recrea_un_slot_expirado(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0

    reloj["valor"] = 1011.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1011.0
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)


@pytest.mark.parametrize(
    "sid_invalido",
    ["", "abc", "A" * 32, "a" * 31, "a" * 33, "../" + "a" * 32],
)
def test_acquire_rechaza_sid_invalido(manager, sid_invalido):
    with pytest.raises(SidInvalido):
        with manager.acquire(sid_invalido):
            pass


def test_acquire_guarda_el_lock_fuera_del_slot(manager, sid, slots_root):
    with manager.acquire(sid):
        assert (slots_root / ".locks" / f"{sid}.lock").exists()
        assert not (slots_root / sid / ".locks").exists()


def test_acquire_evicta_el_slot_menos_reciente(crear_manager, slots_root, reloj):
    manager = crear_manager(max_slots=2)
    with manager.acquire("a" * 32):
        pass
    reloj["valor"] = 1100.0
    with manager.acquire("b" * 32):
        pass
    reloj["valor"] = 1200.0
    with manager.acquire("c" * 32):
        pass

    assert not (slots_root / ("a" * 32)).exists()
    assert (slots_root / ("b" * 32)).exists()
    assert (slots_root / ("c" * 32)).exists()


def test_acquire_falla_si_todos_los_slots_estan_ocupados(crear_manager):
    manager = crear_manager(max_slots=1)
    with manager.acquire("a" * 32):
        with pytest.raises(SlotNoDisponible):
            with manager.acquire("b" * 32):
                pass


def test_reset_elimina_el_slot_y_los_archivos_wal(manager, sid):
    with manager.acquire(sid) as slot:
        slot.db_path.with_name("db.sqlite3-wal").write_text("wal", encoding="utf-8")
        slot.db_path.with_name("db.sqlite3-shm").write_text("shm", encoding="utf-8")
        slot.media_path.joinpath("foto.txt").write_text("otra", encoding="utf-8")

    manager.reset(sid)
    assert not slot.path.exists()
    manager.reset(sid)


def test_reset_rechaza_sid_invalido(manager):
    with pytest.raises(SidInvalido):
        manager.reset("invalido")


def test_cleanup_elimina_slots_expirados(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        pass

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_cleanup_respeta_un_slot_ocupado(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        reloj["valor"] = 1011.0
        assert manager.cleanup() == []
        assert (manager.root / sid).exists()

    reloj["valor"] = 1012.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_cleanup_elimina_slots_sin_meta(manager, slots_root):
    sid = "c" * 32
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    slot_path.joinpath("db.sqlite3").write_text("sin meta", encoding="utf-8")

    assert manager.cleanup() == [sid]
    assert not slot_path.exists()


def test_cleanup_ignora_archivos_sueltos(manager, slots_root):
    slots_root.mkdir(parents=True)
    archivo = slots_root / "no-es-un-slot"
    archivo.write_text("x", encoding="utf-8")

    assert manager.cleanup() == []
    assert archivo.exists()
