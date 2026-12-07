import pytest


@pytest.fixture
def demo_settings(seed_root, slots_root):
    return {
        "DEMO_SLOTS_ROOT": slots_root,
        "DEMO_SEED_DB": seed_root / "db.sqlite3",
        "DEMO_SEED_MEDIA": seed_root / "media",
        "DEMO_TTL_SECONDS": 1800,
        "DEMO_MAX_SLOTS": 20,
        "DEMO_COOKIE_NAME": "demo_sid",
        "DEMO_COOKIE_DOMAIN": "",
        "DEMO_COOKIE_SECURE": False,
        "DEMO_RESET_PATH": "/__demo/reset/",
        "DEMO_BANNER_TEXT": "Demo efímera",
        "DEMO_ALLOW_RESET": True,
        "DEMO_USERNAME": "demo",
    }
