# Data migration to convert TEXT data to BLOB data

from django.db import migrations

def convert_text_to_blob(apps, schema_editor):
    """Convert existing TEXT data to BLOB data"""
    PS = apps.get_model('core', 'PS')
    PS2 = apps.get_model('core', 'PS2')
    
    # Convert PS.translations
    ps_count = 0
    for ps in PS.objects.exclude(translations__isnull=True).exclude(translations=''):
        if ps.translations:
            ps.translations_blob = ps.translations.encode('utf-8')
            ps.save(update_fields=['translations_blob'])
            ps_count += 1
            if ps_count % 1000 == 0:
                print(f"Converted {ps_count} PS records")
    
    # Convert PS2.editions and commentaries
    ps2_count = 0
    for ps2 in PS2.objects.all():
        updated = False
        
        if ps2.editions:
            ps2.editions_blob = ps2.editions.encode('utf-8')
            updated = True
            
        if ps2.commentaries:
            ps2.commentaries_blob = ps2.commentaries.encode('utf-8')
            updated = True
            
        if updated:
            ps2.save(update_fields=['editions_blob', 'commentaries_blob'])
            ps2_count += 1
            if ps2_count % 1000 == 0:
                print(f"Converted {ps2_count} PS2 records")

def reverse_blob_to_text(apps, schema_editor):
    """Reverse conversion: BLOB data back to TEXT data"""
    PS = apps.get_model('core', 'PS')
    PS2 = apps.get_model('core', 'PS2')
    
    # Convert PS.translations back
    for ps in PS.objects.exclude(translations_blob__isnull=True):
        if ps.translations_blob:
            ps.translations = ps.translations_blob.decode('utf-8')
            ps.save(update_fields=['translations'])
    
    # Convert PS2.editions and commentaries back
    for ps2 in PS2.objects.all():
        updated = False
        
        if ps2.editions_blob:
            ps2.editions = ps2.editions_blob.decode('utf-8')
            updated = True
            
        if ps2.commentaries_blob:
            ps2.commentaries = ps2.commentaries_blob.decode('utf-8')
            updated = True
            
        if updated:
            ps2.save(update_fields=['editions', 'commentaries'])

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0026_convert_text_fields_to_blob'),
    ]

    operations = [
        migrations.RunPython(convert_text_to_blob, reverse_blob_to_text),
    ]
