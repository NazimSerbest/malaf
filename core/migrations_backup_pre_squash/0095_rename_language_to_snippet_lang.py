# Migration to rename language field to snippet_lang
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0094_revise_language_constraint'),
    ]

    operations = [
        # Rename language field to snippet_lang
        migrations.RenameField(
            model_name='unifiedannotation',
            old_name='language',
            new_name='snippet_lang',
        ),
    ]


