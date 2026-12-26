from contextlib import contextmanager
from datetime import timedelta
import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import QuerySet
from django.utils.timezone import localdate
from taggit.models import Tag
from wagtail.models import Page, Site

from vvdemo.models import SeedMarker
from blog.models import BlogIndexPage, BlogPage


VERSION = "1"

@contextmanager
def bloqueo_seed_actual():
    yield


class Command(BaseCommand):
    help = "Carga la demo de fragmento de forma idempotente"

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
                self._crear_visitante()
                self._sembrar()

    def _credenciales(self):
        username = os.getenv("SEED_ADMIN_USERNAME", "").strip()
        clave = os.getenv("SEED_ADMIN_PASSWORD", "")
        email = os.getenv("SEED_ADMIN_EMAIL", "").strip()

        if not username or not clave:
            raise CommandError(
                "Defina SEED_ADMIN_USERNAME y SEED_ADMIN_PASSWORD para crear "
                "el administrador del seed."
            )
        return username, clave, email

    def _crear_admin(self, username, password, email):
        if not username or not password:
            return

        Usuario = get_user_model()
        admin, _ = Usuario.objects.get_or_create(
            username=username,
            defaults={"email": email},
        )
        admin.email = email or admin.email
        admin.is_active = True
        admin.is_staff = True
        admin.is_superuser = True
        admin.set_password(password)
        admin.save()

    def _crear_visitante(self):
        Usuario = get_user_model()
        username = getattr(settings, "DEMO_USERNAME", "demo")
        visitante, creado = Usuario.objects.get_or_create(username=username)

        if creado:
            visitante.set_unusable_password()
            visitante.save(update_fields=["password"])

        if not visitante.is_active:
            visitante.is_active = True
            visitante.save(update_fields=["is_active"])

    def _sembrar(self):
        if SeedMarker.objects.filter(proyecto="fragmento").exists():
            return

        call_command("init_site", verbosity=0)  # Crea BlogIndexPage y apunta al Site default

        root = Page.objects.filter(depth=1).first()
        blog = BlogIndexPage.objects.child_of(root).first()
        if blog is None:
            raise CommandError("No se pudo crear la BlogIndexPage de la demo.")

        hoy = localdate()

        for titulo, slug, intro, dias in (
                ("Primer fragmento", "primer-fragmento", "Una primera nota de la demo.", 0),
                ("Segundo fragmento", "segundo-fragmento", "Otra nota para mostrar la navegación.", 1),
                ("Tercer fragmento", "tercer-fragmento", "Un cierre para la muestra.", 2),
        ):
            if BlogPage.objects.filter(slug=slug).exists():
                continue
            post = BlogPage(
                title=titulo,
                slug=slug,
                date=hoy - timedelta(days=dias),
                intro=intro,
                body=f"<p>Contenido de {titulo.lower()}.</p>",
            )
            blog.add_child(instance=post)
            post.tags.add("demo", "fragmento")
            post.save_revision().publish()

        SeedMarker.objects.update_or_create(
            proyecto="fragmento",
            defaults={"version": VERSION},
        )

    def _reset(self):
        QuerySet.delete(Site.objects.all())
        QuerySet.delete(Page.objects.filter(depth__gt=1))
        Page.objects.filter(depth=1).update(numchild=0)
        QuerySet.delete(SeedMarker.objects.filter(proyecto="fragmento"))
        Tag.objects.filter(blog_blogpagetag_items__isnull=True).delete()
