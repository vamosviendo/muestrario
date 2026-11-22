from django.conf import settings

from vvdemo.slots import SlotManager


def get_slot_manager():
    return SlotManager(
        root=settings.DEMO_SLOTS_ROOT,
        seed_db=settings.DEMO_SEED_DB,
        seed_media=settings.DEMO_SEED_MEDIA,
        ttl=settings.DEMO_TTL_SECONDS,
        max_slots=settings.DEMO_MAX_SLOTS,
    )
