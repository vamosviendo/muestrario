from django.contrib import admin

from catalogo.models import Feature, Captura, Proyecto, Tecnologia


class FeatureInline(admin.TabularInline):
    model = Feature
    extra = 0


class CapturaInline(admin.TabularInline):
    model = Captura
    extra = 0


@admin.register(Proyecto)
class ProyectoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug", "demo_activo", "orden")
    list_editable = ("demo_activo", "orden")
    prepopulated_fields = {"slug": ("nombre", )}
    filter_horizontal = ("tecnologias", )
    search_fields = ("nombre", "resumen")
    inlines = (FeatureInline, CapturaInline)


@admin.register(Tecnologia)
class TecnologiaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "slug")
    prepopulated_fields = {"slug": ("nombre", )}
    search_fields = ("nombre", )
