import json
import sqlite3
import stat
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from pathlib import PosixPath

import pytest

from vvdemo.slots import SidInvalido, SlotManager, SlotNoDisponible


def test_manager_usa_valores_por_defecto(seed_root, slots_root):
    """ Verifica los valores por defecto del constructor.
        Sin ``ttl`` ni ``max_slots``, el gestor asume 1800 segundos y 20 slots,
        y deriva el directorio ``.locks`` dentro de la raíz.
    """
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
    """ Comprueba la normalización de los argumentos del constructor.
        Aunque las rutas y los números lleguen como ``str``, el gestor guarda
        las rutas como ``Path`` (aquí ``PosixPath``) y ``ttl``/``max_slots``
        como ``int``.
    """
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


def test_acquire_falla_sin_dejar_temporales_si_no_existe_la_base_semilla(crear_manager, sid, slots_root, tmp_path):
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


def test_acquire_crea_media_vacia_si_falta_la_semilla_de_media(crear_manager, sid, tmp_path):
    """ Si no existe el directorio semilla de media,
        el slot obtiene ``media/`` vacío."""
    manager = crear_manager(seed_media=tmp_path / "no-existe")

    with manager.acquire(sid) as slot:
        assert slot.media_path.is_dir()
        assert list(slot.media_path.iterdir()) == []


@pytest.mark.parametrize("sufijo", ["-wal", "-shm", "-journal"])
def test_acquire_copia_sidecars_de_sqlite(crear_manager, sid, seed_root, sufijo):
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


def test_acquire_no_expira_en_el_limite_del_ttl(crear_manager, sid, reloj):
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
def test_acquire_recrea_slot_con_meta_invalida(manager, sid, slots_root, contenido):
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


def test_acquire_crea_lock_con_permisos_0600(manager, sid, slots_root):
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


def test_acquire_guarda_el_lock_fuera_del_slot(manager, sid, slots_root):
    """ El lock vive en ``.locks/`` bajo la raíz, no dentro del directorio del
        slot. Así, el borrado del slot no se lleva por delante el fichero de
        lock.
    """
    with manager.acquire(sid):
        assert (slots_root / ".locks" / f"{sid}.lock").exists()
        assert not (slots_root / sid / ".locks").exists()


def test_acquire_recrea_un_slot_expirado(crear_manager, sid, reloj):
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


def test_acquire_reutiliza_un_slot_vigente_y_actualiza_last_seen(manager, sid, reloj):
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


def test_acquire_renueva_el_ttl_con_last_seen(crear_manager, sid, reloj):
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


def test_acquire_crea_slot_y_copia_seed(manager, sid, slots_root):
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
def test_acquire_rechaza_sid_invalido(manager, sid_invalido):
    """ ``acquire`` rechaza todo SID que no sea 32 hex en minúsculas. """
    with pytest.raises(SidInvalido):
        with manager.acquire(sid_invalido):
            pass


def test_cleanup_elimina_slots_sin_meta(manager, slots_root):
    """ ``cleanup`` elimina un directorio de slot sin ``meta.json`` legible.
        Devuelve el SID eliminado y borra el directorio completo.
    """
    sid = "c" * 32
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    slot_path.joinpath("db.sqlite3").write_text("sin meta", encoding="utf-8")

    assert manager.cleanup() == [sid]
    assert not slot_path.exists()


def test_cleanup_elimina_slots_expirados(crear_manager, sid, reloj):
    """ ``cleanup`` borra los slots cuyo ``last_seen`` superó el TTL y los
        reporta."""
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        pass

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_cleanup_ignora_directorios_ocultos(manager, slots_root):
    """ ``cleanup`` ignora los directorios ocultos (temporales) de la raíz."""
    slots_root.mkdir(parents=True)
    oculto = slots_root / ".tmp-oculto"
    oculto.mkdir()

    assert manager.cleanup() == []
    assert oculto.exists()


def test_cleanup_ignora_archivos_sueltos(manager, slots_root):
    """ ``cleanup`` ignora los archivos sueltos de la raíz aunque no sean SID.
        Un archivo regular no es un slot y no debe borrarse.
    """
    slots_root.mkdir(parents=True)
    archivo = slots_root / "no-es-un-slot"
    archivo.write_text("x", encoding="utf-8")

    assert manager.cleanup() == []
    assert archivo.exists()


def test_reset_elimina_el_slot_y_los_archivos_wal(manager, sid):
    """ ``reset`` borra el slot completo, incluidos sidecars y media.
        Además comprueba que es idempotente: un segundo ``reset`` no falla.
    """
    with manager.acquire(sid) as slot:
        slot.db_path.with_name("db.sqlite3-wal").write_text("wal", encoding="utf-8")
        slot.db_path.with_name("db.sqlite3-shm").write_text("shm", encoding="utf-8")
        slot.media_path.joinpath("foto.txt").write_text("otra", encoding="utf-8")

    manager.reset(sid)
    assert not slot.path.exists()
    manager.reset(sid)  # No debe fallar


def test_reset_rechaza_sid_invalido(manager):
    """``reset`` valida el SID antes de tocar el filesystem."""
    with pytest.raises(SidInvalido):
        manager.reset("invalido")


def test_cleanup_respeta_un_slot_ocupado(crear_manager, sid, reloj):
    """ ``cleanup`` no borra un slot cuyo lock está tomado, aunque esté
        expirado.
        Una vez liberado el lock, el siguiente ``cleanup`` sí lo elimina.
    """
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        reloj["valor"] = 1011.0
        assert manager.cleanup() == []
        assert (manager.root / sid).exists()

    reloj["valor"] = 1012.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_acquire_libera_el_lock_si_falla_el_contexto(crear_manager, sid, reloj):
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


def test_cleanup_elimina_libres_y_respeta_ocupados(crear_manager, slots_root, reloj):
    """ ``cleanup`` elimina los slots libres y saltea los que siguen en uso.
        Con ``a`` ocupado y ``b`` liberado (ambos expirados), solo ``b`` se
        borra y se informa.
    """
    manager = crear_manager(ttl=10)

    with manager.acquire("a" * 32):
        with manager.acquire("b" * 32):
            pass
        reloj["valor"] = 1011.0
        assert manager.cleanup() == ["b" * 32]
        assert (slots_root / ("a" * 32)).exists()
        assert not (slots_root / ("b" * 32)).exists()


def test_acquire_desaloja_el_slot_menos_reciente(crear_manager, slots_root, reloj):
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


def test_acquire_falla_si_todos_los_slots_estan_ocupados(crear_manager):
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


def test_acquire_recrea_slot_expirado_sin_archivos_obsoletos(crear_manager, sid, reloj):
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


def test_acquire_reutiliza_slot_sin_pisar_sidecars(crear_manager, sid, seed_root, reloj):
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


def test_acquire_no_deja_slot_parcial_si_falla_la_copia(crear_manager, sid, seed_root, slots_root):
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


def test_acquire_crea_media_vacia_si_seed_media_no_es_directorio(crear_manager, sid, tmp_path):
    """ Si la ruta semilla de media existe pero no es un directorio, se ignora.
        El slot obtiene igualmente un ``media/`` vacío en lugar de fallar.
    """
    seed_media = tmp_path / "media.txt"
    seed_media.write_text("no es un directorio", encoding="utf-8")
    manager = crear_manager(seed_media=seed_media)

    with manager.acquire(sid) as slot:
        assert slot.media_path.is_dir()
        assert list(slot.media_path.iterdir()) == []


def test_reset_espera_si_el_slot_esta_ocupado(crear_manager, sid):
    """ ``reset`` debe bloquearse mientras otro proceso mantiene el lock del
        slot.
        Se lanza ``reset`` en otro hilo: no termina mientras el slot está
        adquirido y lo borra al liberarse.
    """
    manager = crear_manager()
    slot_path = manager.root / sid

    with ThreadPoolExecutor(max_workers=1) as executor:
        with manager.acquire(sid):
            futuro = executor.submit(manager.reset, sid)
            with pytest.raises(FutureTimeout):
                futuro.result(timeout=0.2)
            assert slot_path.exists()

        futuro.result(timeout=2)
        assert not slot_path.exists()
