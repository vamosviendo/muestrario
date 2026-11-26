from django.test import override_settings

from vvdemo.conf import get_slot_manager


def test_get_slot_manager_usa_settings(tmp_path):
    with override_settings(
        DEMO_SLOTS_ROOT=tmp_path / "slots",
        DEMO_SEED_DB=tmp_path / "seed.sqlite3",
        DEMO_SEED_MEDIA=tmp_path / "media",
        DEMO_TTL_SECONDS=123,
        DEMO_MAX_SLOTS=7,
    ):
        manager = get_slot_manager()

    assert manager.root == tmp_path / "slots"
    assert manager.seed_db == tmp_path / "seed.sqlite3"
    assert manager.seed_media == tmp_path / "media"
    assert manager.ttl == 123
    assert manager.max_slots == 7
    assert manager.locks_dir == tmp_path / "slots" / ".locks"
