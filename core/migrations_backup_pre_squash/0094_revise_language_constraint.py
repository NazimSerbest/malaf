# Migration to revise language constraint - only require language for ps source_type
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0093_make_language_required'),
    ]

    operations = [
        # Make language field nullable again
        migrations.AlterField(
            model_name='unifiedannotation',
            name='language',
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text="Language of the source text (e.g., 'Greek', 'Latin', 'Arabic'). Required when source_type='ps'.",
                max_length=50,
                null=True
            ),
        ),
        # Add constraint that language is required only when source_type is 'ps'
        migrations.AddConstraint(
            model_name='unifiedannotation',
            constraint=models.CheckConstraint(
                check=models.Q(
                    ~models.Q(source_type='ps') | models.Q(language__isnull=False) & ~models.Q(language='')
                ),
                name='language_required_for_ps'
            ),
        ),
    ]


