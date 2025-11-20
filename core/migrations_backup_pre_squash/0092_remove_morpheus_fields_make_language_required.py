# Generated migration to remove Morpheus fields and make language required
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0091_remove_redundant_qu_fields_and_rename_name_old'),
    ]

    operations = [
        # Remove the old index on source_date_numeric that was left behind from migration 0080
        migrations.RemoveIndex(
            model_name='unifiedannotation',
            name='ua_source_date_numeric_idx',
        ),
        # Remove the Morpheus-related fields that are no longer needed
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='morphological_analysis',
        ),
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='disambiguated_morphology',
        ),
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='ambi_semantics',
        ),
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='ambi_dependency',
        ),
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='disambiguated_semantics',
        ),
        migrations.RemoveField(
            model_name='unifiedannotation',
            name='disambiguated_dependency',
        ),
    ]
