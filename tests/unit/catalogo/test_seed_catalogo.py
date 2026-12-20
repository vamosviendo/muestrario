import pytest
from django.core.management import call_command

from catalogo.models import Captura, Proyecto, Tecnologia


@pytest.mark.django_db
class TestSeedCatalogo:
    def test_crea_los_tres_proyectos(self):
        call_command("seed_catalogo")
        assert Proyecto.cantidad() == 3
        assert set(Proyecto.todes().values_list("slug", flat=True)) == {
            "finper", "wsda", "fragmento",
        }

    def test_genera_una_captura_por_proyecto(self):
        call_command("seed_catalogo")
        for proyecto in Proyecto.todes():
            assert proyecto.capturas.count() == 1

    def test_crea_tecnologias(self):
        call_command("seed_catalogo")
        assert Tecnologia.cantidad() >= 4

    def test_es_idempotente(self):
        call_command("seed_catalogo")
        call_command("seed_catalogo")
        assert Proyecto.cantidad() == 3
        assert Captura.cantidad() == 3

    def test_no_pisa_tecnologias_agregadas_por_admin(self):
        call_command("seed_catalogo")
        proyecto = Proyecto.objects.get(slug="finper")
        extra = Tecnologia.objects.create(nombre="Extra", slug="extra")
        proyecto.tecnologias.add(extra)

        call_command("seed_catalogo")

        assert extra in proyecto.tecnologias.all()
