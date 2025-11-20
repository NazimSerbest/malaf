# Generated migration to add action-based permissions

from django.db import migrations, models


def migrate_disambiguator_permissions(apps, schema_editor):
    """Set can_disambiguate=True for users who currently have can_access_disambiguator=True"""
    UserProfile = apps.get_model('core', 'UserProfile')
    UserProfile.objects.filter(can_access_disambiguator=True).update(can_disambiguate=True)


def migrate_annotator_permissions(apps, schema_editor):
    """Set can_annotate=True for users who currently have annotator_languages"""
    UserProfile = apps.get_model('core', 'UserProfile')
    for profile in UserProfile.objects.all():
        if profile.annotator_languages and len(profile.annotator_languages) > 0:
            profile.can_annotate = True
            profile.save(update_fields=['can_annotate'])


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0084_fix_all_date_ranges_correct_logic'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='can_annotate',
            field=models.BooleanField(default=False, help_text='Allow user to create annotations (batch or individual)'),
        ),
        migrations.AddField(
            model_name='userprofile',
            name='can_disambiguate',
            field=models.BooleanField(default=False, help_text='Allow user to perform disambiguation actions (drag-and-drop)'),
        ),
        migrations.AddIndex(
            model_name='userprofile',
            index=models.Index(fields=['can_disambiguate'], name='user_profile_can_dis_idx'),
        ),
        migrations.AddIndex(
            model_name='userprofile',
            index=models.Index(fields=['can_annotate'], name='user_profile_can_ann_idx'),
        ),
        # Migrate existing data: Set can_disambiguate=True for users who currently have can_access_disambiguator=True
        migrations.RunPython(
            code=migrate_disambiguator_permissions,
            reverse_code=migrations.RunPython.noop
        ),
        # Migrate existing data: Set can_annotate=True for users who currently have annotator_languages
        migrations.RunPython(
            code=migrate_annotator_permissions,
            reverse_code=migrations.RunPython.noop
        ),
    ]

