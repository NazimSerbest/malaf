# Generated migration for updating PS and PS2 name validation rules

from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0014_update_ps_model_choices'),
    ]

    operations = [
        migrations.AlterField(
            model_name='ps',
            name='name',
            field=models.CharField(
                db_index=True, 
                help_text='Unique identifier for the PS record', 
                max_length=40, 
                unique=True, 
                validators=[
                    django.core.validators.MinLengthValidator(1, message='Name cannot be empty'), 
                    django.core.validators.MaxLengthValidator(40, message='Name cannot exceed 40 characters'), 
                    django.core.validators.RegexValidator(
                        message='Name can only contain letters, numbers, hyphens, underscores, dots, spaces, and parentheses', 
                        regex='^[a-zA-Z0-9_.\\s()-]+$'
                    )
                ], 
                verbose_name='Name'
            ),
        ),
        migrations.AlterField(
            model_name='ps2',
            name='name',
            field=models.CharField(
                db_index=True, 
                help_text='Unique identifier corresponding to PS record', 
                max_length=40, 
                unique=True, 
                validators=[
                    django.core.validators.MinLengthValidator(1, message='Name cannot be empty'), 
                    django.core.validators.MaxLengthValidator(40, message='Name cannot exceed 40 characters'), 
                    django.core.validators.RegexValidator(
                        message='Name can only contain letters, numbers, hyphens, underscores, dots, spaces, and parentheses', 
                        regex='^[a-zA-Z0-9_.\\s()-]+$'
                    )
                ], 
                verbose_name='Name'
            ),
        ),
    ]


