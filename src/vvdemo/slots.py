import fcntl
import json
import os
import re
import shutil
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path


SID_RE = re.compile(r"^[0-9a-f]{32}$")


class SidInvalido(ValueError):
    pass


class SlotNoDisponible(RuntimeError):
    pass


class _LockOcupado(RuntimeError):
    pass


@dataclass(frozen=True)
class Slot:
    sid: str
    root: Path
    created_at: float | int
    last_seen: float | int

    @property
    def path(self):
        return self.root / self.sid

    @property
    def db_path(self):
        return self.path / "db.sqlite3"

    @property
    def media_path(self):
        return self.path / "media"

    @property
    def meta_path(self):
        return self.path / "meta.json"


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
        _validar_sid(sid)

        self._preparar_dirs()

        with self._lock(sid):
            slot = self._leer_slot(sid)
            if slot is not None and self._expirado(slot):
                self._eliminar_slot(slot.path)
                slot = None

            if slot is None:
                self._eliminar_slot(self.root / sid)
                self._hacer_espacio()
                slot = self._crear(sid)
            else:
                slot = self._tocar(slot)

            yield slot

    def reset(self, sid):
        _validar_sid(sid)
        self._preparar_dirs()
        with self._lock(sid):
            self._eliminar_slot(self.root / sid)

    def cleanup(self):
        self._preparar_dirs()
        eliminados = []

        for slot_path in self._slots():
            try:
                with self._lock(slot_path.name, blocking=False):
                    slot = self._leer_slot(slot_path.name)
                    if slot is None or self._expirado(slot):
                        self._eliminar_slot(slot_path)
                        eliminados.append(slot_path.name)
            except _LockOcupado:
                continue

        return eliminados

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

    def _preparar_dirs(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.locks_dir.mkdir(parents=True, exist_ok=True)

    def _slots(self):
        if not self.root.exists():
            return []
        return [
            path for path in self.root.iterdir()
            if path.is_dir() and not path.name.startswith(".") and SID_RE.fullmatch(path.name)
        ]

    def _leer_slot(self, sid):
        slot_path = self.root / sid
        if not slot_path.is_dir():
            return None

        meta = self._leer_meta(slot_path / "meta.json")
        if meta is None:
            return None

        return Slot(
            sid=sid,
            root=self.root,
            created_at=float(meta["created_at"]),
            last_seen=float(meta["last_seen"]),
        )

    def _crear(self, sid):
        ahora = time.time()
        slot_path = self.root / sid
        temp_path = self.root / f".{sid}.tmp-{uuid.uuid4().hex}"
        temp_path.mkdir(parents=True)

        try:
            self._copiar_db(temp_path / "db.sqlite3")
            self._copiar_media(temp_path / "media")
            self._escribir_meta(
                temp_path / "meta.json",
                {"sid": sid, "created_at": ahora, "last_seen": ahora},
            )
            temp_path.rename(slot_path)
        except Exception:
            self._eliminar_slot(temp_path)
            raise

        return Slot(sid=sid, root=self.root, created_at=ahora, last_seen=ahora)
        # return Slot(sid=sid, root=self.root, created_at=float(ahora), last_seen=float(ahora))

    def _copiar_db(self, destino):
        if not self.seed_db.is_file():
            raise FileNotFoundError(
                f"No existe la base de datos semilla: {self.seed_db}"
            )

        shutil.copy2(self.seed_db, destino)
        # Los sidecars de SQLite viajan con la base para no perder
        # transacciones pendientes.
        for sufijo in ("-wal", "-shm", "-journal"):
            origen = self.seed_db.with_name(f"{self.seed_db.name}{sufijo}")
            if origen.exists():
                shutil.copy2(origen, destino.with_name(f"{destino.name}{sufijo}"))

    def _copiar_media(self, destino):
        if self.seed_media.is_dir():
            shutil.copytree(self.seed_media, destino)
        else:
            destino.mkdir(parents=True)

    @staticmethod
    def _escribir_meta(meta_path, meta):
        temp_path = meta_path.with_name(f"{meta_path.name}.tmp")
        with open(temp_path, "w", encoding="utf-8") as meta_file:
            json.dump(meta, meta_file)
        os.replace(temp_path, meta_path)

    @staticmethod
    def _leer_meta(meta_path):
        try:
            with open(meta_path, encoding="utf-8") as meta_file:
                meta = json.load(meta_file)
            return {
                "created_at": float(meta["created_at"]),
                "last_seen": float(meta["last_seen"]),
            }
        except (FileNotFoundError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None

    def _tocar(self, slot):
        ahora = time.time()
        self._escribir_meta(
            slot.meta_path,
            {"sid": slot.sid, "created_at": slot.created_at, "last_seen": ahora},
        )
        return Slot(
            sid=slot.sid,
            root=self.root,
            created_at=slot.created_at,
            last_seen=ahora,
        )

    def _expirado(self, slot):
        return time.time() - slot.last_seen > self.ttl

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
                    shutil.rmtree(slot_path)
                    return
            except _LockOcupado:
                continue

        raise SlotNoDisponible("No hay slots de demostración disponibles")

    @staticmethod
    def _eliminar_slot(slot_path):
        if slot_path.exists():
            shutil.rmtree(slot_path, ignore_errors=True)

def _validar_sid(sid):
    if not isinstance(sid, str) or not SID_RE.fullmatch(sid):
        raise SidInvalido(f"SID inválido: {sid!r}")
    return sid
