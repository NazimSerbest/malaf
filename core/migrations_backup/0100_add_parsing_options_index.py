# Generated manually to add index on parsing_options for better search performance

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0099_add_content_char_count'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['parsing_options'], name='ua_parsing_options_idx'),
        ),
    ]

