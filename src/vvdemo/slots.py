import fcntl
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from shutil import copy2, copytree, rmtree
from types import SimpleNamespace


SID_RE = re.compile(r"^[0-9a-f]{32}$")


class SidInvalido(ValueError):
    pass


class SlotNoDisponible(RuntimeError):
    pass


class _LockOcupado(RuntimeError):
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
        if not isinstance(sid, str) or not SID_RE.fullmatch(sid):
            raise SidInvalido(f"SID inválido: {sid!r}")

        with self._lock(sid):
            ahora = time.time()

            # Si no existe la base de datos semilla, no se puede adquirir el slot
            if not self.seed_db.exists():
                raise FileNotFoundError(f"No existe la base de datos semilla {sid}")

            path = self.root / sid
            db_path = path / "db.sqlite3"
            media_path = path / "media"
            meta_path = path / "meta.json"

            # Antes de creaqr un slot nuevo, asegurar cupo
            if not path.exists():
                self._hacer_espacio()

            # Asegurarse de que existe un directorio de media
            path.mkdir(parents=True, exist_ok=True)
            media_path.mkdir(exist_ok=True)

            # Copiar sidecars de base de datos semilla
            for sufijo in ["-wal", "-shm", "-journal"]:
                origen = self.seed_db.with_name(self.seed_db.name + sufijo)
                if origen.exists():
                    copy2(origen, path / origen.name)

            # Si recibe datos meta inválidos, recrea slot.
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    meta = None
                elif not isinstance(meta.get("created_at"), (int, float)):
                    meta = None
                elif not isinstance(meta.get("last_seen"), (int, float)):
                    meta = None
            except (OSError, json.JSONDecodeError):
                meta = None

            # Si el slot no expiró y datos meta son válidos, created_at
            # se persiste y reutiliza
            recrear = meta is None or ahora - meta["last_seen"] > self.ttl  # TODO: extraer _expired
            if recrear:
                copy2(self.seed_db, db_path)
                if self.seed_media.exists():
                    copytree(self.seed_media, media_path, dirs_exist_ok=True)
                created_at = ahora
            else:
                created_at = meta["created_at"]

            meta_path.write_text(
                json.dumps({"sid": sid, "created_at": created_at, "last_seen": ahora}),
                encoding="utf-8"
            )

            yield SimpleNamespace(
                sid=sid,
                root=self.root,
                path=path,
                db_path=db_path,
                media_path=media_path,
                meta_path=meta_path,
                created_at=created_at,
                last_seen=ahora,
            )

    def cleanup(self):
        eliminados = []
        if not self.root.exists():
            return eliminados

        ahora = time.time()
        for slot_path in self.root.iterdir():
            if not slot_path.is_dir() or not SID_RE.fullmatch(slot_path.name):
                continue

            try:
                with self._lock(slot_path.name, blocking=False):
                    meta_path = slot_path / "meta.json"
                    try:
                        meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    except (OSError, json.JSONDecodeError):
                        meta = None

                    if not isinstance(meta, dict):
                        meta = None
                    elif not isinstance(meta.get("created_at"), (int, float)):
                        meta = None
                    elif not isinstance(meta.get("last_seen"), (int, float)):
                        meta = None

                    if meta is None or ahora - meta["last_seen"] > self.ttl:    # TODO: extraer _expired
                        rmtree(slot_path)
                        eliminados.append(slot_path.name)
            except _LockOcupado:
                continue

        return eliminados

    def reset(self, sid):
        if not isinstance(sid, str) or not SID_RE.fullmatch(sid):
            raise SidInvalido(sid)

        rmtree(self.root / sid, ignore_errors=True)

    @contextmanager
    def _lock(self, sid, blocking=True):
        self.locks_dir.mkdir(parents=True, exist_ok=True)
        lock_path = self.locks_dir / f"{sid}.lock"
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)

        flags = fcntl.LOCK_EX
        if not blocking:
            flags |= fcntl.LOCK_NB

        try:
            try:
                fcntl.flock(fd, flags)
            except BlockingIOError as exc:
                raise _LockOcupado(sid) from exc
            yield
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            os.close(fd)

    def _slots(self):
        if not self.root.exists():
            return []
        return [
            path for path in self.root.iterdir()
            if path.is_dir() and not path.name.startswith(".") and SID_RE.fullmatch(path.name)
        ]

    def _last_seen(self, slot_path):
        try:
            meta = json.loads((slot_path / "meta.json").read_text(encoding="utf-8"))
            last_seen = meta["last_seen"]
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            return 0
        return last_seen if isinstance(last_seen, (int, float)) else 0

    def _hacer_espacio(self):
        slots = self._slots()
        if len(slots) < self.max_slots:
            return

        for slot_path in sorted(slots, key=self._last_seen):
            try:
                with self._lock(slot_path.name, blocking=False):
                    rmtree(slot_path)
                    return
            except _LockOcupado:
                continue

        raise SlotNoDisponible("No hay slots de demostración disponibles")