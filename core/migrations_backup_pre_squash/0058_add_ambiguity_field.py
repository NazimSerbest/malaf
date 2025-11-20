# Generated manually to add ambiguity field to UnifiedAnnotation

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0057_extend_user_favorite_model'),
    ]

    operations = [
        migrations.AddField(
            model_name='unifiedannotation',
            name='ambiguity',
            field=models.JSONField(
                blank=True, 
                null=True, 
                help_text='JSON field storing all possible lemmas for ambiguous tokens. Format: {"lemmas": ["lemma1", "lemma2"], "disambiguated_lemma": "lemma1"}'
            ),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='disambiguated_lemma',
            field=models.CharField(
                max_length=255, 
                blank=True, 
                null=True, 
                help_text='The resolved lemma after disambiguation (manual or automatic)'
            ),
        ),
        migrations.AddField(
            model_name='unifiedannotation',
            name='morphological_analysis',
            field=models.JSONField(
                blank=True, 
                null=True, 
                help_text='JSON field storing detailed morphological analysis from Morpheus'
            ),
        ),
    ]

