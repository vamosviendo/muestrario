import datetime
import os

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand

from vvdemo.models import SeedMarker


class Command(BaseCommand):
    help = "Carga la demo de fragmento de forma no destructiva."

    def handle(self, *args, **options):
        self._crear_admin()
        self._crear_visitante()

        call_command("init_site")   # Crea BlogIndexPage y apunta al Site default

        BlogIndexPage = apps.get_model("blog", "BlogIndexPage")
        BlogPage = apps.get_model("blog", "BlogPage")
        blog = BlogIndexPage.objects.first()
        hoy = datetime.date.today()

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
                date=hoy - datetime.timedelta(days=dias),
                intro=intro,
                body=f"<p>Contenido de {titulo.lower()}.</p>",
            )
            blog.add_child(instance=post)
            post.save_revision().publish()

        SeedMarker.objects.update_or_create(
            proyecto="fragmento",
            defaults={"version": "1"},
        )

    def _crear_admin(self):
        username = os.environ.get("SEED_ADMIN_USERNAME", "").strip()
        password = os.environ.get("SEED_ADMIN_PASSWORD")
        email = os.environ.get("SEED_ADMIN_EMAIL", "").strip()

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
        visitante, _ = Usuario.objects.get_or_create(username=username)

        if not visitante.is_active:
            visitante.is_active = True
            visitante.save(update_fields=["is_active"])
