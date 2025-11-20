# Generated manually to add structured question fields to QU model
# This migration preserves existing data by renaming name to name_old

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0089_populate_zotero_uri_from_extra_data'),
    ]

    operations = [
        # Step 1: Rename existing name field to name_old (preserve all data)
        migrations.RenameField(
            model_name='qu',
            old_name='name',
            new_name='name_old',
        ),
        
        # Step 2: Add new name field (nullable initially, will be manually populated)
        migrations.AddField(
            model_name='qu',
            name='name',
            field=models.CharField(
                max_length=400,
                db_index=True,
                null=True,
                blank=True,
                validators=[
                    django.core.validators.MinLengthValidator(1),
                    django.core.validators.MaxLengthValidator(400)
                ],
                help_text="Question text (can contain hyperlinks via UnifiedAnnotation)"
            ),
        ),
        
        # Step 3: Add question_structure JSON field
        migrations.AddField(
            model_name='qu',
            name='question_structure',
            field=models.JSONField(
                default=dict,
                null=True,
                blank=True,
                help_text="Structured question data"
            ),
        ),
        
        # Step 4: Add question_type field (denormalized)
        migrations.AddField(
            model_name='qu',
            name='question_type',
            field=models.CharField(
                max_length=20,
                choices=[
                    ('y/n', 'Yes/No'),
                    ('how', 'How'),
                    ('why', 'Why'),
                    ('when', 'When'),
                    ('where', 'Where'),
                    ('what', 'What'),
                    ('other', 'Other')
                ],
                null=True,
                blank=True,
                db_index=True,
                help_text="Question type (denormalized from question_structure)"
            ),
        ),
        
        # Step 5: Create M2M tables
        migrations.AddField(
            model_name='qu',
            name='subject_tags',
            field=models.ManyToManyField(
                related_name='qu_as_subject',
                blank=True,
                to='core.tag',
                help_text="Tags representing the subject"
            ),
        ),
        
        migrations.AddField(
            model_name='qu',
            name='action_tags',
            field=models.ManyToManyField(
                related_name='qu_as_action',
                blank=True,
                to='core.tag',
                help_text="Tags representing the action"
            ),
        ),
        
        migrations.AddField(
            model_name='qu',
            name='object_tags',
            field=models.ManyToManyField(
                related_name='qu_as_object',
                blank=True,
                to='core.tag',
                help_text="Tags representing the object"
            ),
        ),
        
        # Step 6: Remove old constraint on name (now name_old)
        migrations.RemoveConstraint(
            model_name='qu',
            name='qu_name_not_empty',
        ),
        
        # Step 7: Add new constraint for name (allow null during migration)
        migrations.AddConstraint(
            model_name='qu',
            constraint=models.CheckConstraint(
                check=models.Q(name__isnull=False) | models.Q(name_old__isnull=False),
                name='qu_has_name'
            ),
        ),
        
        # Step 8: Add index for name_old
        migrations.AddIndex(
            model_name='qu',
            index=models.Index(fields=['name_old'], name='qu_name_old_idx'),
        ),
        
        # Step 9: Add index for question_type
        migrations.AddIndex(
            model_name='qu',
            index=models.Index(fields=['question_type'], name='qu_question_type_idx'),
        ),
        
        # Step 10: Update ordering to include name_old as fallback
        migrations.AlterModelOptions(
            name='qu',
            options={
                'verbose_name': 'QU',
                'verbose_name_plural': 'QU',
                'ordering': ['name', 'name_old'],
            },
        ),
    ]



