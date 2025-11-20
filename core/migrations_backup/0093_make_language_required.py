# Migration to make language field required after populating it
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0092_remove_morpheus_fields_make_language_required'),
    ]

    operations = [
        # Make language field required (non-nullable) after populating empty values
        migrations.AlterField(
            model_name='unifiedannotation',
            name='language',
            field=models.CharField(
                max_length=50,
                blank=False,
                null=False,
                db_index=True,
                help_text="Language of the source text (e.g., 'Greek', 'Latin', 'Arabic')"
            ),
        ),
    ]


