from django.conf import settings
from django.db import models
from django.urls import reverse

from vvmodel.fields import PositionField
from vvmodel.models import MiModel


class Tecnologia(MiModel):
    nombre = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=50, unique=True)


class Proyecto(MiModel):
    nombre = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    resumen = models.TextField()
    descripcion = models.TextField(blank=True)
    repositorio_url = models.URLField(blank=True)
    sitio_online_url = models.URLField(blank=True)
    demo_activo = models.BooleanField(default=True)
    orden = models.PositiveIntegerField(default=0)
    tecnologias = models.ManyToManyField(
        Tecnologia, related_name="proyectos", blank=True,
    )

    def get_absolute_url(self):
        return reverse("catalogo:detalle", args=[self.slug])

    def get_demo_url(self):
        if self.demo_activo:
            if settings.DEMO_BASE_DOMAIN:
                return f"{settings.DEMO_SCHEME}://{self.slug}.{settings.DEMO_BASE_DOMAIN}"

            puerto = settings.DEMO_PORTS.get(self.slug)
            if puerto:
                return f"http://localhost:{puerto}/"

        return ""


class Captura(MiModel):
    proyecto = models.ForeignKey(
        Proyecto, related_name="capturas", on_delete=models.CASCADE
    )
    imagen = models.ImageField(upload_to="capturas/")
    alt = models.CharField(max_length=150, blank=True)
    orden = PositionField(campo_colector="proyecto")
