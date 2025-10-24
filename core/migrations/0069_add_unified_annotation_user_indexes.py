# Generated manually for performance optimization

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0068_add_user_profile_indexes_only'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['created_by'], name='ua_created_by_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['updated_by'], name='ua_updated_by_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['created_by', 'created_at'], name='ua_created_by_date_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['updated_by', 'updated_at'], name='ua_updated_by_date_idx'),
        ),
    ]
