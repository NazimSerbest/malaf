# Generated migration to convert TEXT fields to BLOB fields

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0025_remove_ps_tagged_text'),
    ]

    operations = [
        # Step 1: Add new BLOB fields alongside existing TEXT fields
        migrations.AddField(
            model_name='ps',
            name='translations_blob',
            field=models.BinaryField(blank=True, null=True, help_text='Translations stored as binary data'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='editions_blob',
            field=models.BinaryField(blank=True, null=True, help_text='Editions stored as binary data'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='commentaries_blob',
            field=models.BinaryField(blank=True, null=True, help_text='Commentaries stored as binary data'),
        ),
    ]
