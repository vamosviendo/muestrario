from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="SeedMarker",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("proyecto", models.CharField(max_length=50, unique=True)),
                ("version", models.CharField(blank=True, max_length=50)),
                ("creado", models.DateTimeField(auto_now_add=True)),
                ("actualizado", models.DateTimeField(auto_now=True)),
            ],
            options={
                "verbose_name": "marcador de seed",
                "verbose_name_plural": "marcadores de seed",
            },
        ),
    ]
