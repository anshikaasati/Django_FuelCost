"""
Initial migration for the fuel app.

Creates the fuel_fuelstation table with:
  - Natural integer PK (OPIS Truckstop ID)
  - All scalar fields
  - PostGIS geometry(Point, 4326) column
  - GIST spatial index on geom
  - B-tree index on (state, retail_price)
"""
import django.contrib.gis.db.models.fields
import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies: list[tuple[str, str]] = []

    operations = [
        migrations.CreateModel(
            name="FuelStation",
            fields=[
                (
                    "id",
                    models.IntegerField(primary_key=True, serialize=False),
                ),
                ("truckstop_name", models.CharField(max_length=255)),
                ("address", models.CharField(max_length=255)),
                ("city", models.CharField(max_length=100)),
                (
                    "state",
                    models.CharField(db_index=True, max_length=2),
                ),
                (
                    "retail_price",
                    models.DecimalField(
                        db_index=True, decimal_places=4, max_digits=10
                    ),
                ),
                ("latitude", models.FloatField()),
                ("longitude", models.FloatField()),
                (
                    "geom",
                    django.contrib.gis.db.models.fields.PointField(srid=4326),
                ),
                (
                    "created_at",
                    models.DateTimeField(auto_now_add=True),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True),
                ),
            ],
            options={
                "verbose_name": "Fuel Station",
                "verbose_name_plural": "Fuel Stations",
                "ordering": ["retail_price"],
                "indexes": [
                    models.Index(
                        fields=["state", "retail_price"],
                        name="idx_state_price",
                    ),
                ],
            },
        ),
    ]
