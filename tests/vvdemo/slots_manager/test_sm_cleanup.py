def test_elimina_slots_sin_meta(manager, slots_root):
    """ ``cleanup`` elimina un directorio de slot sin ``meta.json`` legible.
        Devuelve el SID eliminado y borra el directorio completo.
    """
    sid = "c" * 32
    slot_path = slots_root / sid
    slot_path.mkdir(parents=True)
    slot_path.joinpath("db.sqlite3").write_text("sin meta", encoding="utf-8")

    assert manager.cleanup() == [sid]
    assert not slot_path.exists()


def test_elimina_slots_expirados(crear_manager, sid, reloj):
    """ ``cleanup`` borra los slots cuyo ``last_seen`` superó el TTL y los
        reporta."""
    manager = crear_manager(ttl=10)
    with manager.acquire(sid):
        pass

    reloj["valor"] = 1011.0
    assert manager.cleanup() == [sid]
    assert not (manager.root / sid).exists()


def test_ignora_directorios_ocultos(manager, slots_root):
    """ ``cleanup`` ignora los directorios ocultos (temporales) de la raíz."""
    slots_root.mkdir(parents=True)
    oculto = slots_root / ".tmp-oculto"
    oculto.mkdir()

    assert manager.cleanup() == []
    assert oculto.exists()


def test_ignora_archivos_sueltos(manager, slots_root):
    """ ``cleanup`` ignora los archivos sueltos de la raíz aunque no sean SID.
        Un archivo regular no es un slot y no debe borrarse.
    """
    slots_root.mkdir(parents=True)
    archivo = slots_root / "no-es-un-slot"
    archivo.write_text("x", encoding="utf-8")

    assert manager.cleanup() == []
    assert archivo.exists()


def test_respeta_un_slot_ocupado(crear_manager, sid, reloj):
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


def test_elimina_slots_libres_y_respeta_ocupados(crear_manager, slots_root, reloj):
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
