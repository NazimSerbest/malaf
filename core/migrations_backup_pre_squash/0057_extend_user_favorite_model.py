# Generated manually for extending UserFavorite model

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0056_add_user_favorite_only'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        # Add new fields to UserFavorite
        migrations.AddField(
            model_name='userfavorite',
            name='favorite_type',
            field=models.CharField(
                choices=[('text', 'Text'), ('tag', 'Tag')],
                default='text',
                help_text='Type of favorite: text or tag',
                max_length=10,
                db_index=True
            ),
        ),
        migrations.AddField(
            model_name='userfavorite',
            name='tag_name',
            field=models.CharField(
                blank=True,
                help_text='Name of the tag (for tag favorites)',
                max_length=255,
                null=True,
                verbose_name='Tag Name'
            ),
        ),
        migrations.AddField(
            model_name='userfavorite',
            name='tag_code',
            field=models.CharField(
                blank=True,
                help_text='Code of the tag (for tag favorites)',
                max_length=255,
                null=True,
                verbose_name='Tag Code'
            ),
        ),
        migrations.AddField(
            model_name='userfavorite',
            name='tag_hierarchy_path',
            field=models.TextField(
                blank=True,
                help_text='Full hierarchy path for the tag (for tag favorites)',
                null=True,
                verbose_name='Tag Hierarchy Path'
            ),
        ),
        
        # Make existing fields nullable
        migrations.AlterField(
            model_name='userfavorite',
            name='author',
            field=models.CharField(
                blank=True,
                help_text='Author of the work (for text favorites)',
                max_length=255,
                null=True,
                verbose_name='Author'
            ),
        ),
        migrations.AlterField(
            model_name='userfavorite',
            name='title',
            field=models.CharField(
                blank=True,
                help_text='Title of the work (for text favorites)',
                max_length=255,
                null=True,
                verbose_name='Title'
            ),
        ),
        migrations.AlterField(
            model_name='userfavorite',
            name='display_name',
            field=models.CharField(
                help_text='Formatted display name for the favorite',
                max_length=512,
                verbose_name='Display Name'
            ),
        ),
        
        # Update Meta options
        migrations.AlterModelOptions(
            name='userfavorite',
            options={
                'ordering': ['user', 'favorite_type', 'display_name'],
                'verbose_name': 'User Favorite',
                'verbose_name_plural': 'User Favorites',
            },
        ),
        
        # Remove old constraint
        migrations.RemoveConstraint(
            model_name='userfavorite',
            name='unique_user_author_title',
        ),
        
        # Add new constraints
        migrations.AddConstraint(
            model_name='userfavorite',
            constraint=models.UniqueConstraint(
                condition=models.Q(('favorite_type', 'text')),
                fields=('user', 'favorite_type', 'author', 'title'),
                name='unique_user_text_favorite'
            ),
        ),
        migrations.AddConstraint(
            model_name='userfavorite',
            constraint=models.UniqueConstraint(
                condition=models.Q(('favorite_type', 'tag')),
                fields=('user', 'favorite_type', 'tag_code'),
                name='unique_user_tag_favorite'
            ),
        ),
        
        # Add new indexes
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['favorite_type'], name='user_favorite_type_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['user', 'favorite_type'], name='user_favorite_user_type_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['tag_name'], name='user_favorite_tag_name_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['tag_code'], name='user_favorite_tag_code_idx'),
        ),
    ]
