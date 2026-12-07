import json
import sqlite3
import stat

import pytest

from vvdemo.slots import SidInvalido, SlotNoDisponible


def test_slot_expone_todas_las_rutas(manager, sid, slots_root):
    """ El slot entregado por ``acquire`` expone todas sus rutas derivadas.
        ``root``, ``path``, ``db_path``, ``media_path`` y ``meta_path`` deben
        apuntar a la ubicación real del slot bajo la raíz.
    """
    with manager.acquire(sid) as slot:
        assert slot.root == slots_root
        assert slot.path == slots_root / sid
        assert slot.db_path == slot.path / "db.sqlite3"
        assert slot.media_path == slot.path / "media"
        assert slot.meta_path == slot.path / "meta.json"


def test_falla_sin_dejar_temporales_si_no_existe_la_base_semilla(crear_manager, sid, slots_root, tmp_path):
    """ ``acquire`` falla con ``FileNotFoundError`` si falta la base semilla.
        El mensaje incluye el SID solicitado y no se deja en disco ni el slot
        ni temporales a medio crear.
    """
    seed_db = tmp_path / "no-existe.sqlite3"
    manager = crear_manager(seed_db=seed_db)

    with pytest.raises(FileNotFoundError, match=f"No existe la base de datos semilla: {seed_db}"):
        with manager.acquire(sid):
            pass

    assert not (slots_root / sid).exists()
    assert list(slots_root.glob(".*.tmp-*")) == []


def test_crea_media_vacia_si_falta_la_semilla_de_media(crear_manager, sid, tmp_path):
    """ Si no existe el directorio semilla de media,
        el slot obtiene ``media/`` vacío."""
    manager = crear_manager(seed_media=tmp_path / "no-existe")

    with manager.acquire(sid) as slot:
        assert slot.media_path.is_dir()
        assert list(slot.media_path.iterdir()) == []


@pytest.mark.parametrize("sufijo", ["-wal", "-shm", "-journal"])
def test_copia_sidecars_de_sqlite(crear_manager, sid, seed_root, sufijo):
    """ Cada sidecar de SQLite (``-wal``, ``-shm``, ``-journal``) se copia
        con la base.
        El parámetro ``sufijo`` recorre los tres nombres posibles y comprueba
        que el contenido llega intacto al slot.
    """
    sidecar = seed_root / f"db.sqlite3{sufijo}"
    sidecar.write_text(f"contenido{sufijo}", encoding="utf-8")
    manager = crear_manager()

    with manager.acquire(sid) as slot:
        destino = slot.db_path.with_name(f"db.sqlite3{sufijo}")
        assert destino.read_text(encoding="utf-8") == f"contenido{sufijo}"


def test_no_expira_en_el_limite_del_ttl(crear_manager, sid, reloj):
    """ En el límite exacto del TTL el slot todavía no expira.
        Con ``ttl=10``, un acceso a los 10 segundos reutiliza el slot y
        conserva ``created_at``.
    """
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
def test_recrea_slot_con_meta_invalida(manager, sid, slots_root, contenido):
    """ Un ``meta.json`` inválido hace que ``acquire`` recree el slot.
        Se parametrizan JSON malformado, objeto vacío, ``created_at`` no
        numérico y ``last_seen`` ausente: en todos los casos se descarta el
        contenido viejo y la base vuelve a copiarse del seed.
    """
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    (slot_path / "meta.json").write_text(contenido, encoding="utf-8")
    (slot_path / "db.sqlite3").write_text("viejo", encoding="utf-8")

    with manager.acquire(sid) as slot:
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)


def test_crea_lock_con_permisos_0600(manager, sid, slots_root):
    """ El fichero de lock se crea con permisos ``0600`` (solo
        lectura/escritura del dueño)."""
    with manager.acquire(sid):
        lock = slots_root / ".locks" / f"{sid}.lock"
        assert stat.S_IMODE(lock.stat().st_mode) == 0o600


def test_meta_no_deja_archivos_temporales(manager, sid):
    """ Publicar el meta no deja restos temporales en el slot.
        No impone el mecanismo de escritura: fija la garantía observable de que
        no queda un ``meta.json.tmp``.
    """
    with manager.acquire(sid) as slot:
        assert not slot.meta_path.with_name("meta.json.tmp").exists()


def test_guarda_el_lock_fuera_del_slot(manager, sid, slots_root):
    """ El lock vive en ``.locks/`` bajo la raíz, no dentro del directorio del
        slot. Así, el borrado del slot no se lleva por delante el fichero de
        lock.
    """
    with manager.acquire(sid):
        assert (slots_root / ".locks" / f"{sid}.lock").exists()
        assert not (slots_root / sid / ".locks").exists()


def test_recrea_un_slot_expirado(crear_manager, sid, reloj):
    """ Un slot con ``last_seen`` vencido se recrea desde el seed.
        Con ``ttl=10``, a los 11 segundos ``created_at`` pasa a ser el nuevo
        instante y la base vuelve a contener los datos de la semilla.
    """
    manager = crear_manager(ttl=10)
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1000.0

    reloj["valor"] = 1011.0
    with manager.acquire(sid) as slot:
        assert slot.created_at == 1011.0
        with sqlite3.connect(slot.db_path) as conn:
            assert conn.execute("SELECT valor FROM demo").fetchone() == ("seed",)


def test_reutiliza_un_slot_vigente_y_actualiza_last_seen(manager, sid, reloj):
    """ Un slot vigente se reutiliza conservando sus datos y renueva
        ``last_seen``.
        La modificación hecha en la base del slot sobrevive al siguiente
        ``acquire``; ``created_at`` no cambia y ``last_seen`` avanza.
    """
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


def test_renueva_el_ttl_con_last_seen(crear_manager, sid, reloj):
    """ El TTL es deslizante: cada acceso reinicia la cuenta desde ``last_seen``.
        Con ``ttl=100``, el acceso a los 1050 renueva el plazo; a los 1120
        (70 s después) el slot sigue vivo aunque hayan pasado 120 s desde su
        creación.
    """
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


def test_crea_slot_y_copia_seed(manager, sid, slots_root):
    """ La creación publica un slot completo derivado del seed.
        Comprueba la identidad (``sid`` y rutas), la copia de media y base, y
        que el ``meta.json`` persistido coincide con el slot entregado.
    """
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
def test_rechaza_sid_invalido(manager, sid_invalido):
    """ ``acquire`` rechaza todo SID que no sea 32 hex en minúsculas. """
    with pytest.raises(SidInvalido):
        with manager.acquire(sid_invalido):
            pass


def test_libera_el_lock_si_falla_el_contexto(crear_manager, sid, reloj):
    """ Si el cuerpo del ``with`` lanza, ``acquire`` propaga y libera el lock.
        La prueba de que el lock se liberó es que ``cleanup`` puede borrar el
        slot inmediatamente después.
    """
    manager = crear_manager(ttl=10)

    with pytest.raises(RuntimeError):
        with manager.acquire(sid):
            raise RuntimeError("falla")

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]


def test_desaloja_el_slot_menos_reciente(crear_manager, slots_root, reloj):
    """ Al llenarse el cupo, ``acquire`` desaloja el slot con menor ``last_seen``.
        Con ``max_slots=2`` y accesos en orden ``a``→``b``→``c``, se desaloja
        ``a`` (el más antiguo) y sobreviven ``b`` y ``c``.
    """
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


def test_falla_si_todos_los_slots_estan_ocupados(crear_manager):
    """ Si el cupo está lleno y el único slot está bloqueado, ``acquire``
        falla.
        Con ``max_slots=1`` y el slot ``a`` en uso, pedir ``b`` lanza
        ``SlotNoDisponible``.
    """
    manager = crear_manager(max_slots=1)
    with manager.acquire("a" * 32):
        with pytest.raises(SlotNoDisponible):
            with manager.acquire("b" * 32):
                pass


def test_recrea_slot_expirado_sin_archivos_obsoletos(crear_manager, sid, reloj):
    """ Al recrear un slot expirado no deben quedar restos de la sesión
        anterior.
    """
    manager = crear_manager(ttl=10)
    with manager.acquire(sid) as slot:
        slot.media_path.joinpath("obsoleto.txt").write_text("viejo", encoding="utf-8")
        slot.db_path.with_name("db.sqlite3-journal").write_text("viejo", encoding="utf-8")

    reloj["valor"] = 1011.0
    with manager.acquire(sid) as slot:
        assert not slot.media_path.joinpath("obsoleto.txt").exists()
        assert not slot.db_path.with_name("db.sqlite3-journal").exists()


def test_reutiliza_slot_sin_pisar_sidecars(crear_manager, sid, seed_root, reloj):
    """ Reutilizar un slot no debe sobrescribir sus sidecars con los del seed.
        El ``-wal`` que el visitante dejó en su slot debe conservarse al
        reingresar.
    """
    (seed_root / "db.sqlite3-wal").write_text("seed", encoding="utf-8")
    manager = crear_manager()

    with manager.acquire(sid) as slot:
        slot.db_path.with_name("db.sqlite3-wal").write_text("slot", encoding="utf-8")

    reloj["valor"] = 1001.0
    with manager.acquire(sid) as slot:
        assert slot.db_path.with_name("db.sqlite3-wal").read_text(encoding="utf-8") == "slot"


def test_no_deja_slot_parcial_si_falla_la_copia(crear_manager, sid, seed_root, slots_root):
    """ Una falla durante la copia no debe publicar un slot a medias.
        Se fuerza el error haciendo que un sidecar semilla sea un directorio;
        el slot no debe existir ni quedar temporales en la raíz.
    """
    (seed_root / "db.sqlite3-wal").mkdir()
    manager = crear_manager()

    with pytest.raises(OSError):
        with manager.acquire(sid):
            pass

    assert not (slots_root / sid).exists()
    assert list(slots_root.glob(".*.tmp-*")) == []


def test_crea_media_vacia_si_seed_media_no_es_directorio(crear_manager, sid, tmp_path):
    """ Si la ruta semilla de media existe pero no es un directorio, se ignora.
        El slot obtiene igualmente un ``media/`` vacío en lugar de fallar.
    """
    seed_media = tmp_path / "media.txt"
    seed_media.write_text("no es un directorio", encoding="utf-8")
    manager = crear_manager(seed_media=seed_media)

    with manager.acquire(sid) as slot:
        assert slot.media_path.is_dir()
        assert list(slot.media_path.iterdir()) == []
