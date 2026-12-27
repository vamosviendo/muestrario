import pytest
from django.core.exceptions import ValidationError

from catalogo.models import Proyecto
from tests.utils import crear_proyecto


pytestmark = pytest.mark.django_db


def test_se_ordena_por_orden_y_nombre():
    tercero = crear_proyecto("tercero", orden=2)
    primero = crear_proyecto("primero", orden=1)
    segundo = crear_proyecto("segundo", orden=1)
    assert list(Proyecto.todes()) == [primero, segundo, tercero]


def test_slug_unico(proyecto):
    with pytest.raises(ValidationError):
        crear_proyecto(nombre="otro")
