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

    def test_no_pisa_campos_editados_por_admin(self):
        call_command("seed_catalogo")
        proyecto = Proyecto.objects.get(slug="finper")
        proyecto.nombre = "Finper editado"
        proyecto.resumen = "Resumen editado por el admin"
        proyecto.save()

        call_command("seed_catalogo")
        proyecto.refresh_from_db()

        assert proyecto.nombre == "Finper editado"
        assert proyecto.resumen == "Resumen editado por el admin"

    def test_sin_reset_no_borra_contenido_ajeno(self):
        call_command("seed_catalogo")
        Proyecto.objects.create(
            nombre="Proyecto extra",
            slug="extra",
            resumen="Creado por el admin",
        )
        Tecnologia.objects.create(nombre="Tecnología extra", slug="extra-tech")

        call_command("seed_catalogo")

        assert Proyecto.objects.filter(slug="extra").exists()
        assert Tecnologia.objects.filter(slug="extra-tech").exists()

    def test_reset_borra_contenido_ajeno_y_recrea_la_semilla(self):
        call_command("seed_catalogo")
        Proyecto.objects.create(
            nombre="Proyecto extra",
            slug="extra",
            resumen="Creado por el admin",
        )
        Tecnologia.objects.create(nombre="Tecnología extra", slug="extra-tech")

        call_command("seed_catalogo", "--reset")

        assert Proyecto.cantidad() == 3
        assert Captura.cantidad() == 3
        assert not Proyecto.objects.filter(slug="extra").exists()
        assert not Tecnologia.objects.filter(slug="extra-tech").exists()

    def test_reset_es_idempotente(self):
        call_command("seed_catalogo", "--reset")
        call_command("seed_catalogo", "--reset")

        assert Proyecto.cantidad() == 3
        assert Captura.cantidad() == 3
