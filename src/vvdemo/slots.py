from contextlib import contextmanager


class SidInvalido(ValueError):
    pass


class SlotNoDisponible(RuntimeError):
    pass


class SlotManager:
    def __init__(self, **kwargs):
        pass

    @contextmanager
    def acquire(self, sid):
        pass