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


def test_acquire_falla_si_no_existe_la_base_semilla(crear_manager, sid, slots_root, tmp_path):
    manager = crear_manager(seed_db=tmp_path / "no-existe.sqlite3")

    with pytest.raises(FileNotFoundError, match=f"No existe la base de datos semilla {sid}"):
        with manager.acquire(sid):
            pass

    assert not (slots_root / sid).exists()
    assert list(slots_root.glob(".*.tmp-*")) == []


def test_acquire_crea_media_vacia_si_falta_la_semilla_de_media(crear_manager, sid, tmp_path):
    manager = crear_manager(seed_media=tmp_path / "no-existe")

    with manager.acquire(sid) as slot:
        assert slot.media_path.is_dir()
        assert list(slot.media_path.iterdir()) == []


@pytest.mark.parametrize("sufijo", ["-wal", "-shm", "-journal"])
def test_acquire_copia_sidecars_de_sqlite(crear_manager, sid, seed_root, sufijo):
    sidecar = seed_root / f"db.sqlite3{sufijo}"
    sidecar.write_text(f"contenido{sufijo}", encoding="utf-8")
    manager = crear_manager()

    with manager.acquire(sid) as slot:
        destino = slot.db_path.with_name(f"db.sqlite3{sufijo}")
        assert destino.read_text(encoding="utf-8") == f"contenido{sufijo}"


def test_acquire_no_expira_en_el_limite_del_ttl(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0

    reloj["valor"] = 1010.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0


@pytest.mark.parametrize(
    "contenido",
    [
        "no es json",
        "{}",
        '{"created_at": "x", "last_seen": 1}',
        '{"created_at": 1}',
    ],
)
def test_acquire_recrea_slot_con_meta_invalida(manager, sid, slots_root, contenido):
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    (slot_path / "meta.json").write_text(contenido, encoding="utf-8")
    (slot_path / "db.sqlite3").write_text("viejo", encoding="utf-8")

    with manager.acquire(sid) as slot:
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)


def test_acquire_crea_lock_con_permisos_0600(manager, sid, slots_root):
    with manager.acquire(sid):
        lock = slots_root / ".locks" / f"{sid}.lock"
        assert stat.S_IMODE(lock.stat().st_mode) == 0o600


def test_meta_no_deja_archivos_temporales(manager, sid):
    with manager.acquire(sid) as slot:
        assert not slot.meta_path.with_name("meta.json.tmp").exists()


def test_acquire_guarda_el_lock_fuera_del_slot(manager, sid, slots_root):
    with manager.acquire(sid):
        assert (slots_root / ".locks" / f"{sid}.lock").exists()
        assert not (slots_root / sid / ".locks").exists()


def test_acquire_recrea_un_slot_expirado(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0

    reloj["valor"] = 1011.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1011.0
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)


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


def test_acquire_renueva_el_ttl_con_last_seen(crear_manager, sid, reloj):
    manager = crear_manager(ttl=100)
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0

    reloj["valor"] = 1050.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0
        assert slot.last_seen == 1050.0

    reloj["valor"] = 1120.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0
        assert slot.last_seen == 1120.0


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


@pytest.mark.parametrize(
    "sid_invalido",
    ["", "abc", "A" * 32, "a" * 31, "a" * 33, "../" + "a" * 32, None, 123, b"a" * 32],
    ids=["vacio", "corto", "mayusculas", "31-caracteres", "33-caracteres", "path-traversal", "none", "int", "bytes"],
)
def test_acquire_rechaza_sid_invalido(manager, sid_invalido):
    with pytest.raises(SidInvalido):
        with manager.acquire(sid_invalido):
            pass


def test_cleanup_elimina_slots_sin_meta(manager, slots_root):
    sid = "c" * 32
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    slot_path.joinpath("db.sqlite3").write_text("sin meta", encoding="utf-8")

    assert manager.cleanup() == [sid]
    assert not slot_path.exists()


def test_cleanup_elimina_slots_expirados(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        pass

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_cleanup_ignora_directorios_ocultos(manager, slots_root):
    slots_root.mkdir(parents=True)
    oculto = slots_root / ".tmp-oculto"
    oculto.mkdir()

    assert manager.cleanup() == []
    assert oculto.exists()


def test_cleanup_ignora_archivos_sueltos(manager, slots_root):
    slots_root.mkdir(parents=True)
    archivo = slots_root / "no-es-un-slot"
    archivo.write_text("x", encoding="utf-8")

    assert manager.cleanup() == []
    assert archivo.exists()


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


def test_cleanup_respeta_un_slot_ocupado(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        reloj["valor"] = 1011.0
        assert manager.cleanup() == []
        assert (manager.root / sid).exists()

    reloj["valor"] = 1012.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_acquire_libera_el_lock_si_falla_el_contexto(crear_manager, sid, reloj):
    manager = crear_manager(ttl=10)

    with pytest.raises(RuntimeError):
        with manager.acquire(sid):
            raise RuntimeError("falla")

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]


def test_cleanup_elimina_libres_y_respeta_ocupados(crear_manager, slots_root, reloj):
    manager = crear_manager(ttl=10)

    with manager.acquire("a" * 32):
        with manager.acquire("b" * 32):
            pass
        reloj["valor"] = 1011.0
        assert manager.cleanup() == ["b" * 32]
        assert (slots_root / ("a" * 32)).exists()
        assert not (slots_root / ("b" * 32)).exists()


def test_acquire_desaloja_el_slot_menos_reciente(crear_manager, slots_root, reloj):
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
