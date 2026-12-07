from pathlib import PosixPath

from vvdemo.slots import SlotManager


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
