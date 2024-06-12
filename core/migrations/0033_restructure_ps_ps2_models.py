# Generated manually for PS/PS2 model restructuring

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0032_drop_ps_translations'),
    ]

    operations = [
        # Add new PS fields
        migrations.AddField(
            model_name='ps',
            name='author',
            field=models.CharField(blank=True, help_text='Author of the passage', max_length=255, null=True, verbose_name='Author'),
        ),
        migrations.AddField(
            model_name='ps',
            name='title',
            field=models.CharField(blank=True, help_text='Title of the work', max_length=255, null=True, verbose_name='Title'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level1',
            field=models.CharField(blank=True, help_text='First level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 1'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level1_number',
            field=models.CharField(blank=True, help_text='Number for first level passage', max_length=50, null=True, verbose_name='Passage Level 1 Number'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level2',
            field=models.CharField(blank=True, help_text='Second level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 2'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level2_number',
            field=models.CharField(blank=True, help_text='Number for second level passage', max_length=50, null=True, verbose_name='Passage Level 2 Number'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level3',
            field=models.CharField(blank=True, help_text='Third level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 3'),
        ),
        migrations.AddField(
            model_name='ps',
            name='passage_level3_number',
            field=models.CharField(blank=True, help_text='Number for third level passage', max_length=50, null=True, verbose_name='Passage Level 3 Number'),
        ),
        migrations.AddField(
            model_name='ps',
            name='content_text',
            field=models.TextField(blank=True, help_text='Main content text of the passage', null=True, verbose_name='Content Text'),
        ),
        migrations.AddField(
            model_name='ps',
            name='source',
            field=models.CharField(blank=True, help_text='Source of the passage', max_length=255, null=True, verbose_name='Source'),
        ),
        migrations.AddField(
            model_name='ps',
            name='lang',
            field=models.CharField(blank=True, help_text='Language code of the passage', max_length=10, null=True, verbose_name='Language'),
        ),
        
        # Add new PS2 fields
        migrations.AddField(
            model_name='ps2',
            name='author',
            field=models.CharField(blank=True, help_text='Author of the passage', max_length=255, null=True, verbose_name='Author'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='title',
            field=models.CharField(blank=True, help_text='Title of the work', max_length=255, null=True, verbose_name='Title'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level1',
            field=models.CharField(blank=True, help_text='First level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 1'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level1_number',
            field=models.CharField(blank=True, help_text='Number for first level passage', max_length=50, null=True, verbose_name='Passage Level 1 Number'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level2',
            field=models.CharField(blank=True, help_text='Second level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 2'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level2_number',
            field=models.CharField(blank=True, help_text='Number for second level passage', max_length=50, null=True, verbose_name='Passage Level 2 Number'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level3',
            field=models.CharField(blank=True, help_text='Third level of passage hierarchy', max_length=255, null=True, verbose_name='Passage Level 3'),
        ),
        migrations.AddField(
            model_name='ps2',
            name='passage_level3_number',
            field=models.CharField(blank=True, help_text='Number for third level passage', max_length=50, null=True, verbose_name='Passage Level 3 Number'),
        ),
        
        # Change PS2 binary fields to text fields
        migrations.AlterField(
            model_name='ps2',
            name='editions',
            field=models.TextField(blank=True, help_text='Information about editions', null=True, verbose_name='Editions'),
        ),
        migrations.AlterField(
            model_name='ps2',
            name='commentaries',
            field=models.TextField(blank=True, help_text='Information about commentaries', null=True, verbose_name='Commentaries'),
        ),
        migrations.AlterField(
            model_name='ps2',
            name='translations',
            field=models.TextField(blank=True, help_text='Information about translations', null=True, verbose_name='Translations'),
        ),
    ]
