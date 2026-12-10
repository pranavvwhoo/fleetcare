import apps.fleet.models
from django.db import migrations, models
import uuid


def populate_vehicle_codes(apps, schema_editor):
    vehicle_model = apps.get_model("fleet", "Vehicle")
    for vehicle in vehicle_model.objects.filter(vehicle_code__isnull=True).iterator():
        vehicle.vehicle_code = f"FC-{uuid.uuid4().hex.upper()}"
        vehicle.save(update_fields=["vehicle_code"])


class Migration(migrations.Migration):

    dependencies = [
        ("fleet", "0003_alter_driver_licence_number_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="vehicle",
            name="vehicle_code",
            field=models.CharField(
                editable=False,
                max_length=35,
                null=True,
            ),
        ),
        migrations.RunPython(populate_vehicle_codes, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vehicle",
            name="vehicle_code",
            field=models.CharField(
                default=apps.fleet.models.generate_vehicle_code,
                editable=False,
                max_length=35,
                unique=True,
            ),
        ),
    ]
