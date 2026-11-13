from django.conf import settings
from django.db import models
from django.urls import reverse

from vvmodel.fields import PositionField
from vvmodel.models import MiModel


class Tecnologia(MiModel):
    nombre = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=50, unique=True)

    form_fields = ("nombre", "slug")

    class Meta:
        ordering = ("nombre", )
        verbose_name = "tecnología"
        verbose_name_plural = "tecnologías"

    def __str__(self):
        return self.nombre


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

    form_fields = (
        "nombre",
        "slug",
        "resumen",
        "descripcion",
        "repositorio_url",
        "sitio_online_url",
        "demo_activo",
        "orden",
        "tecnologias",
    )

    class Meta:
        ordering = ("orden", "nombre")

    def __str__(self):
        return self.nombre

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


class Feature(MiModel):
    proyecto = models.ForeignKey(
        Proyecto, related_name="features", on_delete = models.CASCADE,
    )
    descripcion = models.CharField(max_length=200)
    implementada = models.BooleanField(default=False)
    orden = PositionField(campo_colector="proyecto")

    form_fields = ("proyecto", "descripcion", "implementada", "orden")

    class Meta:
        ordering = ("proyecto", "orden")

    def __str__(self):
        return f"{self.proyecto}: {self.descripcion}"


class Captura(MiModel):
    proyecto = models.ForeignKey(
        Proyecto, related_name="capturas", on_delete=models.CASCADE
    )
    imagen = models.ImageField(upload_to="capturas/")
    alt = models.CharField(max_length=150, blank=True)
    orden = PositionField(campo_colector="proyecto")

    form_fields = ("proyecto", "imagen", "alt", "orden")

    class Meta:
        ordering = ("proyecto", "orden")

    def __str__(self):
        return f"{self.proyecto}: " + self.alt or f"Captura {self.pk}"
