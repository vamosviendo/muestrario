import fcntl
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from contextlib import contextmanager

import pytest

from vvdemo import slots
from vvdemo.slots import bloqueo_seed


def _tomar_bloqueo(seed_db):
    with bloqueo_seed(seed_db):
        return True


def _adquirir(manager, sid):
    with manager.acquire(sid) as slot:
        return slot


def test_bloqueo_seed_es_exclusivo(seed_root):
    seed_db = seed_root / "db.sqlite3"

    with ThreadPoolExecutor(max_workers=1) as pool:
        with bloqueo_seed(seed_db):
            futuro = pool.submit(_tomar_bloqueo, seed_db)
            with pytest.raises(FutureTimeout):
                futuro.result(timeout=0.2)

        assert futuro.result(timeout=2) is True


def test_bloqueo_seed_crea_el_archivo_de_lock(seed_root):
    seed_db = seed_root / "db.sqlite3"

    with bloqueo_seed(seed_db):
        assert (seed_root / ".seed.lock").exists()


def test_copiar_db_usa_el_bloqueo(crear_manager, monkeypatch, sid):
    eventos = []

    @contextmanager
    def bloqueo_falso(seed_db):
        eventos.append(seed_db)
        yield

    monkeypatch.setattr(slots, "bloqueo_seed", bloqueo_falso)
    manager = crear_manager()

    with manager.acquire(sid):
        pass

    assert eventos == [manager.seed_db]


def test_acquire_espera_si_el_seed_esta_bloqueado(crear_manager, sid, seed_root):
    manager = crear_manager()
    seed_db = seed_root / "db.sqlite3"

    with ThreadPoolExecutor(max_workers=1) as pool:
        with bloqueo_seed(seed_db):
            futuro = pool.submit(_adquirir, manager, sid)
            with pytest.raises(FutureTimeout):
                futuro.result(timeout=0.2)

        futuro.result(timeout=2)

    assert (manager.root / sid).exists()


def test_acquire_reutiliza_slot_sin_esperar_el_bloqueo_de_seed(
    crear_manager, sid, seed_root
):
    manager = crear_manager()
    seed_db = seed_root / "db.sqlite3"

    with manager.acquire(sid):
        pass

    with ThreadPoolExecutor(max_workers=1) as pool:
        with bloqueo_seed(seed_db):
            futuro = pool.submit(_adquirir, manager, sid)
            assert futuro.result(timeout=1).sid == sid


def test_acquire_espera_si_el_seed_se_crea_bajo_el_bloqueo(
    crear_manager, sid, tmp_path
):
    seed_db = tmp_path / "seed_nuevo" / "db.sqlite3"
    manager = crear_manager(seed_db=seed_db)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with bloqueo_seed(seed_db):
            futuro = pool.submit(_adquirir, manager, sid)
            with pytest.raises(FutureTimeout):
                futuro.result(timeout=0.2)

            # Simula al escritor que crea el seed mientras tiene el lock
            seed_db.touch()

        slot = futuro.result(timeout=2)

    assert slot.db_path.is_file()


def test_bloqueo_seed_cierra_el_fd_si_falla_el_desbloqueo(seed_root, monkeypatch):
    seed_db = seed_root / "db.sqlite3"
    eventos = []

    def flock_fallido(fd, operacion):
        eventos.append((fd, operacion))
        if operacion == fcntl.LOCK_UN:
            raise OSError("falla al desbloquear")

    monkeypatch.setattr(slots.fcntl, "flock", flock_fallido)

    with bloqueo_seed(seed_db):
        pass

    fd = eventos[0][0]
    assert eventos[0][1] == fcntl.LOCK_EX
    assert eventos[1] == (fd, fcntl.LOCK_UN)
    with pytest.raises(OSError):
        os.fstat(fd)
