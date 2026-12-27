import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_get_absolute_url_devuelve_url_de_detalle_con_slug(proyecto):
    assert proyecto.get_absolute_url() == reverse("catalogo:detalle", args=[proyecto.slug])
