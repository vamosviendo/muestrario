import json
import time
from contextlib import contextmanager
from pathlib import Path
from shutil import copy2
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
        # Si no existe la base de datos semilla, no se puede adquirir el slot
        if not self.seed_db.exists():
            raise FileNotFoundError(f"No existe la base de datos semilla {sid}")

        path = self.root / sid
        media_path = path / "media"
        meta_path = path / "meta.json"

        # Asegurarse de que existe un directorio de media
        path.mkdir(parents=True, exist_ok=True)
        media_path.mkdir(exist_ok=True)

        # Copiar sidecars de base de datos semilla
        for sufijo in ["-wal", "-shm", "-journal"]:
            origen = self.seed_db.with_name(self.seed_db.name + sufijo)
            if origen.exists():
                copy2(origen, path / origen.name)

        # Si el slot no expiró, created_at se persiste y reutiliza
        ahora = time.time()
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if ahora - meta["created_at"] > self.ttl:   # TODO: Si, como supongo, esto slot expirado, debe ser extraído
                created_at = ahora
            else:
                created_at = meta["created_at"]
        else:
            created_at = ahora

        meta_path.write_text(json.dumps({"created_at": created_at}), encoding="utf-8")

        yield SimpleNamespace(
            root=self.root,
            path=path,
            db_path=path / "db.sqlite3",
            media_path=media_path,
            meta_path=meta_path,
            created_at=created_at,
        )
