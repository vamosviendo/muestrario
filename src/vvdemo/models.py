from django.db import models


class SeedMarker(models.Model):
    proyecto = models.CharField(max_length=50, unique=True)
    version = models.CharField(max_length=50, blank=True)
    creado = models.DateTimeField(auto_now_add=True)
    actualizado = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "marcador de seed"
        verbose_name_plural = "marcadores de seed"

    def __str__(self):
        return f"{self.proyecto} {self.version}".strip()
