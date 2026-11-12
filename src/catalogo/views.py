from django.shortcuts import render
from django.views.generic import ListView, View

from catalogo.models import Proyecto


class ListaProyectosView(ListView):
    model = Proyecto
    template_name = "catalogo/lista.html"
    context_object_name = "proyectos"


class DetalleProyectoView(View):
    pass
