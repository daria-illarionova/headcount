from django.db import migrations


def backfill_time_zone(apps, schema_editor):
    Club = apps.get_model("clubs", "Club")
    Club.objects.filter(time_zone__isnull=True).update(time_zone="America/Toronto")


class Migration(migrations.Migration):
    dependencies = [("clubs", "0002_club_time_zone")]

    operations = [migrations.RunPython(backfill_time_zone, migrations.RunPython.noop)]