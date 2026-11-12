from django.conf import settings
from django.db import models
from django.urls import reverse

from vvmodel.models import MiModel


class Proyecto(MiModel):
    nombre = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    resumen = models.TextField()
    demo_activo = models.BooleanField(default=True)
    orden = models.PositiveIntegerField(default=0)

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
