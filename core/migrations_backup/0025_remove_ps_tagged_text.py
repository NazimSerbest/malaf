# Generated migration to remove PS.content_text field

from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0024_add_default_to_jsonfields'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='ps',
            name='content_text',
        ),
    ]
