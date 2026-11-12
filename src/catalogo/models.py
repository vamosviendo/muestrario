from django.db import models

from vvmodel.models import MiModel


class Proyecto(MiModel):
    nombre = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    resumen = models.TextField()
    orden = models.PositiveIntegerField(default=0)
