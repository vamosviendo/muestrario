from contextlib import contextmanager
from pathlib import Path


class SidInvalido(ValueError):
    pass


class SlotNoDisponible(RuntimeError):
    pass


class SlotManager:
    def __init__(self, root, seed_db, seed_media, ttl=1800, max_slots=20):
        self.root = Path(root)
        self.seed_db = Path(seed_db)
        self.seed_media = Path(seed_media)
        self.ttl = int(ttl)
        self.max_slots = int(max_slots)
        self.locks_dir = self.root / ".locks"

    @contextmanager
    def acquire(self, sid):
        pass