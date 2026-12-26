from contextlib import contextmanager
from datetime import date

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

pytest.importorskip("diario")

from diario.models import Cotizacion, Cuenta, Moneda, Movimiento, Titular  # noqa: E402
from vvdemo.management.commands import seed_finper as seed_finper_module    # noqa: E402
from vvdemo.management.commands.seed_finper import Command  # noqa: E402
from vvdemo.models import SeedMarker  # noqa: E402


@pytest.fixture
def entorno_admin(monkeypatch):
    clave = "clave-finper"
    monkeypatch.setenv("SEED_ADMIN_USERNAME", "admin_finper")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", clave)
    return {"username": "admin_finper", "password": clave}


@pytest.mark.django_db
class TestSeedFinper:
    def test_crea_los_datos_de_la_demo(self, entorno_admin):
        call_command("seed_finper")

        assert Moneda.cantidad() == 2
        assert set(Moneda.todes().values_list("sk", flat=True)) == {"p", "usd"}
        assert Cotizacion.cantidad() >= 3
        assert Titular.cantidad() == 1
        assert Cuenta.cantidad() == 2
        assert Movimiento.cantidad() == 10
        assert SeedMarker.objects.filter(proyecto="finper").exists()

    def test_crea_el_admin_configurado(self, entorno_admin):
        call_command("seed_finper")

        admin = get_user_model().objects.get(username=entorno_admin["username"])
        assert admin.check_password(entorno_admin["password"])
        assert admin.is_active
        assert admin.is_staff
        assert admin.is_superuser

    def test_reactiva_admin_existente(self, entorno_admin):
        Usuario = get_user_model()
        Usuario.objects.create(username=entorno_admin["username"], is_active=False)

        call_command("seed_finper")

        admin = Usuario.objects.get(username=entorno_admin["username"])
        assert admin.is_active

    def test_es_idempotente(self, entorno_admin):
        call_command("seed_finper")
        call_command("seed_finper")

        assert Moneda.cantidad() == 2
        assert Cotizacion.cantidad() >= 3
        assert Titular.cantidad() == 1
        assert Cuenta.cantidad() == 2
        assert Movimiento.cantidad() == 10
        assert SeedMarker.objects.filter(proyecto="finper").count() == 1

    def test_reset_reconstruye_la_demo(self, entorno_admin):
        call_command("seed_finper")
        Titular.crear(sk="extra", nombre="Titular extra", fecha_alta=date.today())

        call_command("seed_finper", "--reset")

        assert Titular.cantidad() == 1
        assert not Titular.filtro(sk="extra").exists()
        assert Cuenta.cantidad() == 2
        assert Movimiento.cantidad() == 10
        assert SeedMarker.objects.filter(proyecto="finper").count() == 1

    def test_exige_credenciales_de_admin(self, monkeypatch):
        monkeypatch.delenv("SEED_ADMIN_USERNAME", raising=False)
        monkeypatch.delenv("SEED_ADMIN_PASSWORD", raising=False)

        with pytest.raises(CommandError):
            call_command("seed_finper")

    def test_falla_del_seed_no_deja_datos_parciales(self, entorno_admin, monkeypatch):
        sembrar = Command._sembrar

        def sembrar_y_fallar(self):
            sembrar(self)
            raise RuntimeError("falla simulada")

        monkeypatch.setattr(Command, "_sembrar", sembrar_y_fallar)

        with pytest.raises(RuntimeError):
            call_command("seed_finper")

        assert Moneda.cantidad() == 0
        assert not SeedMarker.objects.exists()
        assert not get_user_model().objects.filter(username=entorno_admin["username"]).exists()

    def test_segunda_corrida_preserva_ediciones_y_datos_ajenos(self, entorno_admin):
        call_command("seed_finper")

        movimiento = Movimiento.todes().first()
        movimiento.concepto = "Concepto editable por admin"
        movimiento.save()

        Titular.crear(sk="extra", nombre="Titular extra", fecha_alta=date.today())

        call_command("seed_finper")

        assert Movimiento.tomar(pk=movimiento.pk).concepto == "Concepto editable por admin"
        assert Titular.filtro(sk="extra").exists()

    def test_toma_el_bloqueo_del_seed(self, entorno_admin, monkeypatch):
        eventos = []

        @contextmanager
        def bloqueo_falso():
            eventos.append("bloquea")
            yield
            eventos.append("libera")

        original = Command._sembrar

        def sembrar(self):
            eventos.append("sembrar")
            original(self)

        monkeypatch.setattr(seed_finper_module, "bloqueo_seed_actual", bloqueo_falso)
        monkeypatch.setattr(Command, "_sembrar", sembrar)

        call_command("seed_finper")

        assert eventos == ["bloquea", "sembrar", "libera"]
