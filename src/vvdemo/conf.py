from contextlib import nullcontext
from pathlib import Path

from django.conf import settings
from django.db import connection

from vvdemo.slots import SlotManager, bloqueo_seed


def get_slot_manager():
    return SlotManager(
        root=settings.DEMO_SLOTS_ROOT,
        seed_db=settings.DEMO_SEED_DB,
        seed_media=settings.DEMO_SEED_MEDIA,
        ttl=settings.DEMO_TTL_SECONDS,
        max_slots=settings.DEMO_MAX_SLOTS,
    )


def bloqueo_seed_actual():
    """Bloquea la base semilla de la conexión actual.

    Las bases SQLite en memoria (tests) no tienen archivo que bloquear.
    """
    nombre = connection.settings_dict.get("NAME")
    if not nombre or nombre == ":memory:" or str(nombre).startswith("file:"):
        return nullcontext()
    return bloqueo_seed(Path(nombre))
