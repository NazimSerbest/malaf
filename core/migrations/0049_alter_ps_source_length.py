from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0048_remove_tag_code_constraint_first'),
    ]

    operations = [
        migrations.AlterField(
            model_name='ps',
            name='source',
            field=models.CharField(max_length=500, verbose_name='Source', blank=True, null=True, help_text='Source of the passage'),
        ),
    ]










