from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0031_merge_20251002_1410'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='ps',
            name='translations',
        ),
    ]


