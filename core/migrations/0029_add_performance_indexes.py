# Migration to add performance indexes for batch operations

from django.db import migrations, models

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0028_remove_old_text_fields'),
    ]

    operations = [
        # Add indexes for QUAnnotation table
        migrations.RunSQL(
            "CREATE INDEX IF NOT EXISTS idx_quannotation_record_tag ON core_quannotation (text_record_id, tag_id);",
            reverse_sql="DROP INDEX IF EXISTS idx_quannotation_record_tag;"
        ),
        migrations.RunSQL(
            "CREATE INDEX IF NOT EXISTS idx_quannotation_tag_record ON core_quannotation (tag_id, text_record_id);",
            reverse_sql="DROP INDEX IF EXISTS idx_quannotation_tag_record;"
        ),
        migrations.RunSQL(
            "CREATE INDEX IF NOT EXISTS idx_quannotation_position ON core_quannotation (text_record_id, start_offset, end_offset);",
            reverse_sql="DROP INDEX IF EXISTS idx_quannotation_position;"
        ),
        
        
        # Add indexes for QU table
        migrations.RunSQL(
            "CREATE INDEX IF NOT EXISTS idx_qu_answer ON core_qu (answer);",
            reverse_sql="DROP INDEX IF EXISTS idx_qu_answer;"
        ),
    ]
