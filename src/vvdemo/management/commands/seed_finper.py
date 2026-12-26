import os
from contextlib import contextmanager
from datetime import timedelta

from django.db import transaction
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from diario.models import Moneda, Cotizacion, Titular, CuentaInteractiva, Movimiento, Dia, SaldoDiario, Cuenta
from vvdemo.models import SeedMarker


VERSION = "1"


@contextmanager
def bloqueo_seed_actual():
    yield

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Elimina los datos de la demo y los vuelve a crear"
        )

    def handle(self, *args, **options):
        with bloqueo_seed_actual():
            username, clave, email = self._credenciales()

            with transaction.atomic():
                if options["reset"]:
                    self._reset()
                self._crear_admin(username, clave, email)
                self._sembrar()

    def _credenciales(self):
        username = os.getenv("SEED_ADMIN_USERNAME", "").strip()
        clave = os.getenv("SEED_ADMIN_PASSWORD")
        email = os.getenv("SEED_ADMIN_EMAIL", "").strip()

        if not username or not clave:
            raise CommandError("Se requieren las credenciales de admin")
        return username, clave, email

    def _crear_admin(self, username, clave, email):
        Usuario = get_user_model()
        usuario, _ = Usuario.objects.get_or_create(
            username=username,
            defaults={"email": email}
        )

        usuario.email = email or usuario.email
        usuario.is_active = True
        usuario.is_staff = True
        usuario.is_superuser = True
        usuario.set_password(clave)
        usuario.save()

    def _sembrar(self):
        if SeedMarker.objects.filter(proyecto="finper").exists():
            return

        hoy = timezone.localdate()

        peso = Moneda.crear(sk="p", nombre="Peso")
        dolar = Moneda.crear(sk="usd", nombre="Dólar")

        for dias in (2, 1, 0):
            Cotizacion.crear(
                moneda=dolar,
                fecha=hoy - timedelta(days=dias),
                importe_compra = 1000 + dias,
                importe_venta = 1050 + dias,
            )

        titular = Titular.crear(
            sk="titular_demo",
            nombre="Titular Demo",
            fecha_alta=hoy - timedelta(days=30),
        )

        caja = CuentaInteractiva.crear(
            nombre="Caja",
            sk="caja",
            titular=titular,
            moneda=peso,
            fecha_creacion=hoy - timedelta(days=30),
        )
        banco = CuentaInteractiva.crear(
            nombre="Banco",
            sk="banco",
            titular=titular,
            moneda=peso,
            fecha_creacion=hoy - timedelta(days=30),
        )

        movimientos = (
            ("Venta de servicios", 120000, caja, None),
            ("Compra de insumos", 18000, None, caja),
            ("Transferencia a banco", 50000, banco, caja),
            ("Pago de alquiler", 35000, None, banco),
            ("Cobro de cliente", 80000, banco, None),
            ("Gastos de transporte", 7500, None, caja),
            ("Venta de curso", 45000, caja, None),
            ("Servicios online", 12500, None, banco),
            ("Aporte de capital", 100000, banco, None),
            ("Retiro para gastos", 20000, None, caja),
        )
        for indice, (concepto, importe, entrada, salida) in enumerate(movimientos):
            fecha = hoy - timedelta(days=9 - indice)
            Movimiento.crear(
                concepto=concepto,
                importe=importe,
                cta_entrada=entrada,
                cta_salida=salida,
                dia=Dia.crear(fecha=fecha),
            )

        SeedMarker.objects.update_or_create(proyecto="finper", defaults={"version": VERSION})

    def _reset(self):
        SeedMarker.objects.filter(proyecto="finper").delete()
        Movimiento.todes().delete()
        SaldoDiario.todes().delete()
        Dia.todes().delete()
        for cuenta in Cuenta.todes():
            cuenta.delete()
        Titular.todes().delete()
        Cotizacion.todes().delete()
        Moneda.todes().delete()
        SeedMarker.objects.filter(proyecto="finper").delete()
