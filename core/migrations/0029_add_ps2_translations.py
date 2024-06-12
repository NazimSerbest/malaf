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
        migrations.AddField(
            model_name='ps2',
            name='translations',
            field=models.BinaryField(blank=True, null=True, verbose_name='Translations', help_text='Information about translations (stored as binary data)'),
        ),
        migrations.RunPython(copy_ps_translations_to_ps2, reverse_noop),
    ]


