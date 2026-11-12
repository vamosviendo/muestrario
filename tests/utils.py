from catalogo.models import Proyecto


def crear_proyecto(slug="finper", **kwargs):
    datos = {
        "nombre": slug.title(),
        "slug": slug,
        "resumen": f"Resumen de {slug}",
    }
    datos.update(kwargs)
    return Proyecto.crear(**datos)
