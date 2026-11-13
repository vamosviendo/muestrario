from django.views.generic import DetailView, ListView

from catalogo.models import Proyecto


class ListaProyectosView(ListView):
    model = Proyecto
    template_name = "catalogo/lista.html"
    context_object_name = "proyectos"

    def get_queryset(self):
        return (
            Proyecto.objects
                # .prefetch_related("tecnologias", "features", "capturas")
                .order_by("orden", "nombre")
        )


class DetalleProyectoView(DetailView):
    model = Proyecto
    template_name = "catalogo/detalle.html"
    context_object_name = "proyecto"
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        return Proyecto.objects.prefetch_related(
            "tecnologias", "features", "capturas",
        )

