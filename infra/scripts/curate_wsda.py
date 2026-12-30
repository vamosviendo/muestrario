#!/usr/bin/env python3
"""Cura la base y los media de wsda para una demo pública."""
import argparse
import os
import shutil
import sqlite3
from pathlib import Path, PurePosixPath


TABLAS_A_LIMPIAR = [
    "wagtailcore_pagelogentry",
    "wagtailcore_modellogentry",
    "wagtailcore_comment",
    "wagtailcore_commentreply",
    "wagtailcore_groupapprovaltask_groups",
    "wagtailcore_groupapprovaltask",
    "wagtailcore_workflowpage",
    "wagtailcore_workflowtask",
    "wagtailcore_workflowcontenttype",
    "wagtailcore_workflowstate",
    "wagtailcore_taskstate",
    "wagtailcore_workflow",
    "wagtailcore_task",
    "wagtailcore_uploadedfile",
    "wagtailcore_apitoken",
    "wagtailcore_pagesubscription",
    "wagtailcore_pageviewrestriction",
    "wagtailcore_pageviewrestriction_groups",
    "wagtailcore_grouppagepermission",
    "wagtailcore_groupcollectionpermission",
    "wagtailcore_groupsitepermission",
    "wagtailcore_collectionviewrestriction",
    "wagtailcore_collectionviewrestriction_groups",
    "wagtailcore_referenceindex",
    "wagtailadmin_editingsession",
    "wagtailadmin_formstate",
    "wagtailadmin_admin",
    "wagtailusers_userprofile",
    "wagtailforms_formsubmission",
    "wagtailsearch_indexentry",
    "wagtailsearch_query",
    "django_session",
    "django_admin_log",
    "auth_user_groups",
    "auth_user_user_permissions",
]


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-db", required=True, type=Path)
    parser.add_argument("--source-media", required=True, type=Path)
    parser.add_argument("--dest-dir", required=True, type=Path)
    parser.add_argument("--hostname", default="wsda.hernandotejedor.com.ar")
    parser.add_argument("--port", type=int, default=443)
    parser.add_argument("--demo-username", default="demo")
    return parser.parse_args()


def copiar_db(origen, destino):
    for sufijo in ("-wal", "-shm", "-journal"):
        Path(f"{destino}{sufijo}").unlink(missing_ok=True)
    destino.unlink(missing_ok=True)

    src = sqlite3.connect(f"file:{origen}?mode=ro", uri=True)
    dst = sqlite3.connect(destino)
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()


def ruta_segura(nombre):
    ruta = PurePosixPath(nombre)
    if ruta.is_absolute() or ".." in ruta.parts:
        raise ValueError(f"Ruta de media no permitida: {nombre!r}")
    return Path(*ruta.parts)


def copiar_media(origen, destino, nombres):
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)

    faltantes = []
    for nombre in sorted(set(nombres)):
        if not nombre:
            continue
        relativa = ruta_segura(nombre)
        archivo_origen = origen / relativa
        archivo_destino = destino / relativa
        if not archivo_origen.is_file():
            faltantes.append(nombre)
            continue
        archivo_destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(archivo_origen, archivo_destino)

    return faltantes


def limpiar_tablas():
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        existentes = {fila[0] for fila in cursor.fetchall()}
        cursor.execute("PRAGMA foreign_keys = OFF")
        for tabla in TABLAS_A_LIMPIAR:
            if tabla in existentes:
                cursor.execute(f'DELETE FROM "{tabla}"')
        cursor.execute("PRAGMA foreign_keys = ON")


def curar(args):
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.db import connections
    from wagtail.documents.models import Document
    from wagtail.images.models import Image, Rendition
    from wagtail.models import Page, PageViewRestriction, Revision, Site

    site = Site.objects.order_by("id").first()
    if site is None:
        root = Page.objects.filter(depth=1).first()
        if root is None:
            raise RuntimeError("La base no tiene página raíz de Wagtail")
        site = Site(
            root_page=root,
            hostname=args.hostname,
            port=args.port,
            site_name="wsda demo",
            is_default_site=True,
        )

    root = site.root_page
    keep = set(Page.objects.filter(live=True).values_list("id", flat=True))
    keep.add(root.id)

    for page in Page.objects.filter(id__in=list(keep)):
        keep.update(page.get_ancestors().values_list("id", flat=True))

    restringidas = PageViewRestriction.objects.values_list("page_id", flat=True)
    for page in Page.objects.filter(id__in=list(restringidas)):
        keep.difference_update(
            page.get_descendants(inclusive=True).values_list("id", flat=True)
        )

    keep.add(root.id)

    for page in Page.objects.exclude(id__in=keep).order_by("-depth"):
        page.delete()

    Page.objects.all().update(live_revision=None, latest_revision=None)
    limpiar_tablas()
    Revision.objects.all().delete()

    User = get_user_model()
    demo, _ = User.objects.get_or_create(username=args.demo_username)
    demo.is_active = True
    demo.is_staff = False
    demo.is_superuser = False
    demo.set_unusable_password()
    demo.save()

    Page.objects.all().update(owner=demo)
    User.objects.exclude(pk=demo.pk).delete()

    Site.objects.exclude(pk=site.pk).delete()
    site.root_page = root
    site.hostname = args.hostname
    site.port = args.port
    site.site_name = "wsda demo"
    site.is_default_site = True
    site.save()

    nombres = [
        *Image.objects.values_list("file", flat=True),
        *Rendition.objects.values_list("file", flat=True),
        *Document.objects.values_list("file", flat=True),
    ]
    faltantes = copiar_media(args.source_media, args.dest_dir / "media", nombres)

    call_command("rebuild_references_index", verbosity=0)
    call_command("update_index", verbosity=0)

    connections.close_all()
    with sqlite3.connect(args.dest_dir / "db.sqlite3") as conn:
        violaciones = conn.execute("PRAGMA foreign_key_check").fetchall()
        if violaciones:
            raise RuntimeError(
                "La base curada tiene claves foráneas inválidas: "
                f"{violaciones[:10]}"
            )
        conn.execute("VACUUM")

    print(f"Páginas conservadas: {Page.objects.count()}")
    print(f"Imágenes: {Image.objects.count()}")
    print(f"Documentos: {Document.objects.count()}")
    if faltantes:
        print("Media faltante:")
        for nombre in faltantes:
            print(f"  - {nombre}")


def main():
    args = parse_args()
    args.dest_dir.mkdir(parents=True, exist_ok=True)
    copiar_db(args.source_db, args.dest_dir / "db.sqlite3")

    os.environ["DJANGO_SETTINGS_MODULE"] = "wlili.settings.production"
    os.environ["DJANGO_DB_PATH"] = str(args.dest_dir / "db.sqlite3")
    os.environ["DJANGO_ALLOWED_HOST"] = args.hostname
    os.environ["DJANGO_SECRET_KEY"] = "curation-only"

    import django
    django.setup()
    curar(args)


if __name__ == "__main__":
    main()
