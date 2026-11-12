from django.urls import path

from . import views

app_name = "catalogo"

urlpatterns = [
    path("", views.ListaProyectosView.as_view(), name="lista"),
    path("<slug:slug>/", views.DetalleProyectoView.as_view(), name="detalle"),
]
