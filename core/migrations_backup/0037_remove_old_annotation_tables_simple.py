# Generated manually for removing old annotation tables

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0035_remove_unnecessary_ps2_fields'),
    ]

    operations = [
        migrations.DeleteModel(
            name='TagAnnotation',
        ),
        migrations.DeleteModel(
            name='UnifiedAnnotation',
        ),
    ]
