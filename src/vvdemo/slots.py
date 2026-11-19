from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace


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
        if not self.seed_db.exists():
            raise FileNotFoundError(f"No existe la base de datos semilla {sid}")

        path = self.root / sid
        yield SimpleNamespace(
            root=self.root,
            path=path,
            db_path=path / "db.sqlite3",
            media_path=path / "media",
            meta_path=path / "meta.json",
        )
