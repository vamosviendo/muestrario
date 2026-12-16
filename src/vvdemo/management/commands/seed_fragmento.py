import datetime

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand

from vvdemo.models import SeedMarker


class Command(BaseCommand):
    help = "Carga la demo de fragmento de forma no destructiva."

    def handle(self, *args, **options):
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
