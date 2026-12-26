import datetime
from contextlib import contextmanager

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from vvdemo.management.commands.seed_fragmento import Command
from vvdemo.management.commands import seed_fragmento as seed_fragmento_module

pytest.importorskip("wagtail")
pytest.importorskip("blog")

from blog.models import BlogIndexPage, BlogPage, BlogPageTag  # noqa: E402
from taggit.models import Tag
from wagtail.models import Page, Site  # noqa: E402

from vvdemo.models import SeedMarker  # noqa: E402


@pytest.fixture
def entorno_admin(monkeypatch):
    clave = "clave-fragmento"
    monkeypatch.setenv("SEED_ADMIN_USERNAME", "admin_fragmento")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", clave)
    return {"username": "admin_fragmento", "password": clave}


@pytest.mark.django_db
class TestSeedFragmento:
    def test_crea_los_datos_de_la_demo(self, entorno_admin):
        call_command("seed_fragmento")

        assert Site.objects.filter(is_default_site=True).count() == 1
        assert BlogIndexPage.objects.count() == 1
        assert BlogPage.objects.live().count() == 3
        for post in BlogPage.objects.live().public():
            assert post.tags.count() >= 1
        assert SeedMarker.objects.filter(proyecto="fragmento").exists()

    def test_crea_el_admin_y_el_visitante(self, entorno_admin):
        call_command("seed_fragmento")

        admin = get_user_model().objects.get(username=entorno_admin["username"])
        assert admin.check_password(entorno_admin["password"])
        assert admin.is_staff

        visitante = get_user_model().objects.get(username="demo")
        assert not visitante.has_usable_password()
        assert not visitante.is_staff
        assert not visitante.is_superuser

    def test_es_idempotente(self, entorno_admin):
        call_command("seed_fragmento")
        call_command("seed_fragmento")

        assert BlogIndexPage.objects.count() == 1
        assert BlogPage.objects.live().count() == 3
        assert SeedMarker.objects.filter(proyecto="fragmento").count() == 1

    def test_reset_reconstruye_la_demo(self, entorno_admin):
        call_command("seed_fragmento")
        blog = BlogIndexPage.objects.first()
        extra = BlogPage(
            title="Extra",
            slug="extra",
            date=datetime.date.today(),
            intro="Extra",
        )
        blog.add_child(instance=extra)
        extra.save_revision().publish()
        extra.tags.add("tag-extra")
        extra.save()
        assert BlogPageTag.objects.filter(tag__name="tag-extra").exists()

        root = Page.objects.get(depth=1)
        otra = Page(title="Otra", slug="otra")
        root.add_child(instance=otra)
        Site.objects.create(hostname="extra.test", root_page=root)

        call_command("seed_fragmento", "--reset")

        assert not BlogPage.objects.filter(slug="extra").exists()
        assert not BlogPageTag.objects.filter(tag__name="tag-extra").exists()
        assert not Tag.objects.filter(
            name="tag-extra",
            blog_blogpagetag_items__isnull=True,
        ).exists()
        assert not Page.objects.filter(pk=otra.pk).exists()
        assert not Site.objects.filter(hostname="extra.test").exists()
        root.refresh_from_db()
        assert BlogIndexPage.objects.count() == 1
        assert BlogPage.objects.live().count() == 3
        assert SeedMarker.objects.filter(proyecto="fragmento").count() == 1

    def test_exige_credenciales_de_admin(self, monkeypatch):
        monkeypatch.delenv("SEED_ADMIN_USERNAME", raising=False)
        monkeypatch.delenv("SEED_ADMIN_PASSWORD", raising=False)

        with pytest.raises(CommandError):
            call_command("seed_fragmento")

    def test_segunda_corrida_no_recrea_lo_borrado_por_el_admin(self, entorno_admin):
        call_command("seed_fragmento")
        BlogPage.objects.filter(slug="primer-fragmento").delete()

        call_command("seed_fragmento")

        assert not BlogPage.objects.filter(slug="primer-fragmento").exists()
        assert BlogPage.objects.live().count() == 2
        assert SeedMarker.objects.filter(proyecto="fragmento").count() == 1

    def test_falla_si_init_site_no_crea_el_blog(self, entorno_admin, monkeypatch):
        monkeypatch.setattr(
            "vvdemo.management.commands.seed_fragmento.call_command",
            lambda *args, **kwargs: None,
        )

        with pytest.raises(CommandError):
            call_command("seed_fragmento")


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

        monkeypatch.setattr(seed_fragmento_module, "bloqueo_seed_actual", bloqueo_falso)
        monkeypatch.setattr(Command, "_sembrar", sembrar)

        call_command("seed_fragmento")

        assert eventos == ["bloquea", "sembrar", "libera"]
