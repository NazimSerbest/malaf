# Migration to add performance indexes and PS2 translations field

from django.db import migrations, models


def copy_ps_translations_to_ps2(apps, schema_editor):
    PS = apps.get_model('core', 'PS')
    PS2 = apps.get_model('core', 'PS2')
    db_alias = schema_editor.connection.alias

    # Iterate over PS2 and fill translations from PS by matching name
    for ps2 in PS2.objects.using(db_alias).all():
        ps = PS.objects.using(db_alias).filter(name=ps2.name).first()
        if not ps:
            continue
        # Only copy if PS2 translations is empty and PS has translations
        if getattr(ps2, 'translations', None) in (None, b'') and getattr(ps, 'translations', None):
            ps2.translations = ps.translations
            ps2.save(update_fields=['translations'])


def reverse_noop(apps, schema_editor):
    # Do not delete data on reverse; schema removal is handled by migration unapply
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0028_remove_old_text_fields'),
    ]

    operations = [
        # Add translations field to PS2 model
        migrations.AddField(
            model_name='ps2',
            name='translations',
            field=models.BinaryField(blank=True, null=True, verbose_name='Translations', help_text='Information about translations (stored as binary data)'),
        ),
        migrations.RunPython(copy_ps_translations_to_ps2, reverse_noop),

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
