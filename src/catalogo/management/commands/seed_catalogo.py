from io import BytesIO

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont
from catalogo.models import Captura, Proyecto, Tecnologia

TECNOLOGIAS = [
    ("python", "Python"),
    ("django", "Django"),
    ("wagtail", "Wagtail"),
    ("sqlite", "SQLite"),
    ("tinymce", "TinyMCE"),
    ("html-css", "HTML/CSS"),
]

PROYECTOS = [
    {
        "slug": "finper",
        "nombre": "finper",
        "resumen": "Sistema contable personal en forma de aplicación web.",
        "descripcion": (
            "Registro de cuentas, movimientos, titulares y cotizaciones. "
            "Permite consultar saldos históricos y verificar la consistencia "
            "de los datos."
        ),
        "repositorio_url": "https://github.com/vamosviendo/finper",
        "sitio_online_url": "",
        "tecnologias": ["python", "django", "sqlite"],
        "orden": 1,
        "color": "#1f6feb",
    },
    {
        "slug": "wsda",
        "nombre": "wsda",
        "resumen": "Sitio web CMS para una artista, construido con Wagtail.",
        "descripcion": (
            "Sitio de exhibición de obra con páginas editables, imágenes, "
            "documentos y búsqueda. Incluye una versión online en "
            "lilianamedela.com.ar."
        ),
        "repositorio_url": "https://github.com/vamosviendo/wsda",
        "sitio_online_url": "https://lilianamedela.com.ar",
        "tecnologias": ["python", "django", "wagtail", "sqlite"],
        "orden": 2,
        "color": "#8250df",
    },
    {
        "slug": "fragmento",
        "nombre": "fragmento",
        "resumen": "Herramienta para escritores basada en fragmentos.",
        "descripcion": (
            "Editor de publicaciones con soporte para texto enriquecido, "
            "imágenes, etiquetas y navegación por fecha."
        ),
        "repositorio_url": "https://github.com/vamosviendo/fragmento",
        "sitio_online_url": "",
        "tecnologias": ["python", "django", "wagtail", "sqlite", "tinymce"],
        "orden": 3,
        "color": "#1a7f37",
    },
]


class Command(BaseCommand):
    help = "Carga los proyectos del catálogo de forma idempotente."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Elimina datos del catálogo y tecnologías y los vuelve a crear"
        )

    def handle(self, *args, **options):
        if options["reset"]:
            self._reset()

        tecnologias = self._crear_tecnologias()

        for datos in PROYECTOS:
            proyecto, creado = Proyecto.objects.get_or_create(
                slug=datos["slug"],
                defaults={
                    "nombre": datos["nombre"],
                    "resumen": datos["resumen"],
                    "descripcion": datos["descripcion"],
                    "repositorio_url": datos["repositorio_url"],
                    "sitio_online_url": datos["sitio_online_url"],
                    "demo_activo": True,
                    "orden": datos["orden"],
                },
            )
            proyecto.tecnologias.add(
                *[tecnologias[slug] for slug in datos["tecnologias"]]
            )
            self._crear_captura(proyecto, datos["color"])
            if creado:
                self.stdout.write(
                    self.style.SUCCESS(f"Proyecto creado: {proyecto.nombre}")
                )

    def _crear_tecnologias(self):
        tecnologias = {}
        for slug, nombre in TECNOLOGIAS:
            tecnologia, _ = Tecnologia.objects.get_or_create(
                slug=slug,
                defaults={"nombre": nombre},
            )
            tecnologias[slug] = tecnologia
        return tecnologias

    def _crear_captura(self, proyecto, color):
        if proyecto.capturas.exists():
            return
        imagen = Image.new("RGB", (1200, 750), color)
        dibujo = ImageDraw.Draw(imagen)
        fuente = ImageFont.load_default(size=72)
        texto = proyecto.nombre
        caja = dibujo.textbbox((0, 0), texto, font=fuente)
        ancho = caja[2] - caja[0]
        alto = caja[3] - caja[1]
        dibujo.text(
            ((1200 - ancho) / 2, (750 - alto) / 2),
            texto,
            fill="white",
            font=fuente,
        )
        buffer = BytesIO()
        imagen.save(buffer, format="PNG")
        captura = Captura(
            proyecto=proyecto,
            alt=f"Captura de {proyecto.nombre}",
        )
        captura.imagen.save(
            f"{proyecto.slug}.png",
            ContentFile(buffer.getvalue()),
            save=False,
        )
        captura.save()

    def _reset(self):
        Proyecto.objects.all().delete()
        Tecnologia.objects.all().delete()
