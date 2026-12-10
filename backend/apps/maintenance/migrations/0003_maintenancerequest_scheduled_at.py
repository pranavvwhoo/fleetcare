from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("maintenance", "0002_maintenancerecord_maintenance_cost_nonnegative"),
    ]

    operations = [
        migrations.AddField(
            model_name="maintenancerequest",
            name="scheduled_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name="maintenancerequest",
            index=models.Index(fields=["scheduled_at"], name="maint_req_sched_idx"),
        ),
    ]
