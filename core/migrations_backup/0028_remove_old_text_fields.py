# Final migration to remove old TEXT fields and rename BLOB fields

from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0027_migrate_text_to_blob_data'),
    ]

    operations = [
        # Remove old TEXT fields
        migrations.RemoveField(
            model_name='ps',
            name='translations',
        ),
        migrations.RemoveField(
            model_name='ps2',
            name='editions',
        ),
        migrations.RemoveField(
            model_name='ps2',
            name='commentaries',
        ),
        # Rename BLOB fields to original names
        migrations.RenameField(
            model_name='ps',
            old_name='translations_blob',
            new_name='translations',
        ),
        migrations.RenameField(
            model_name='ps2',
            old_name='editions_blob',
            new_name='editions',
        ),
        migrations.RenameField(
            model_name='ps2',
            old_name='commentaries_blob',
            new_name='commentaries',
        ),
    ]
