# Generated manually for UserFavorite model only

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0055_ps_century_earliest_num_and_more'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='UserFavorite',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('author', models.CharField(help_text='Author of the work', max_length=255, verbose_name='Author')),
                ('title', models.CharField(help_text='Title of the work', max_length=255, verbose_name='Title')),
                ('display_name', models.CharField(help_text='Formatted display name (Author - Title)', max_length=512, verbose_name='Display Name')),
                ('created_at', models.DateTimeField(auto_now_add=True, db_index=True, help_text='When this favorite was created')),
                ('updated_at', models.DateTimeField(auto_now=True, help_text='When this favorite was last updated')),
                ('user', models.ForeignKey(help_text='User who owns this favorite', on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': 'User Favorite',
                'verbose_name_plural': 'User Favorites',
                'ordering': ['user', 'author', 'title'],
            },
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['user'], name='user_favorite_user_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['author'], name='user_favorite_author_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['title'], name='user_favorite_title_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['user', 'author'], name='user_favorite_user_author_idx'),
        ),
        migrations.AddIndex(
            model_name='userfavorite',
            index=models.Index(fields=['created_at'], name='user_favorite_created_idx'),
        ),
        migrations.AddConstraint(
            model_name='userfavorite',
            constraint=models.UniqueConstraint(fields=('user', 'author', 'title'), name='unique_user_author_title'),
        ),
    ]
