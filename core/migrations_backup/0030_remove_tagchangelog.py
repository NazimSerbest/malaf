# Migration to remove legacy TagChangeLog table

from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0029_add_performance_indexes'),
    ]

    operations = [
        migrations.DeleteModel(
            name='TagChangeLog',
        ),
    ]
