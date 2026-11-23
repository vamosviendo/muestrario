from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

import pytest

from vvdemo.slots import SidInvalido


def test_elimina_el_slot_y_los_archivos_wal(manager, sid):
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


def test_rechaza_sid_invalido(manager):
    """``reset`` valida el SID antes de tocar el filesystem."""
    with pytest.raises(SidInvalido):
        manager.reset("invalido")


def test_espera_si_el_slot_esta_ocupado(crear_manager, sid):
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
