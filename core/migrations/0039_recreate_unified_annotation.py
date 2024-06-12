# Generated manually to fix migration dependency issue

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0037_remove_old_annotation_tables_simple'),
    ]

    operations = [
        # First, recreate the UnifiedAnnotation model that was deleted in 0037
        migrations.CreateModel(
            name='UnifiedAnnotation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('target_type', models.CharField(choices=[('tag', 'Tag'), ('ps', 'PS Record'), ('qu', 'QU Record'), ('tag_relationship', 'Tag Relationship')], max_length=20)),
                ('start_offset', models.IntegerField(help_text='Character position where annotation starts')),
                ('end_offset', models.IntegerField(help_text='Character position where annotation ends')),
                ('snippet', models.CharField(help_text='The text snippet that represents this annotation', max_length=255)),
                ('annotation_type', models.CharField(default='Manual', max_length=20)),
                ('confidence', models.FloatField(default=1.0, help_text='Annotation confidence score')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('created_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to=settings.AUTH_USER_MODEL)),
                ('source_ps', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='annotations', to='core.ps')),
                ('source_qu', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='annotations', to='core.qu')),
                ('source_tag', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='source_annotations', to='core.tag')),
                ('target_ps', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='target_annotations', to='core.ps')),
                ('target_qu', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='target_annotations', to='core.qu')),
                ('target_tag', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='target_annotations', to='core.tag')),
                ('updated_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_unified_annotations', to=settings.AUTH_USER_MODEL)),
                # Name fields from 0038
                ('source_ps_name', models.CharField(blank=True, help_text='Name of the source PS record', max_length=500, null=True)),
                ('source_qu_name', models.CharField(blank=True, help_text='Name of the source QU record', max_length=500, null=True)),
                ('source_tag_name', models.CharField(blank=True, help_text='Name of the source Tag', max_length=500, null=True)),
                ('target_ps_name', models.CharField(blank=True, help_text='Name of the target PS record', max_length=500, null=True)),
                ('target_qu_name', models.CharField(blank=True, help_text='Name of the target QU record', max_length=500, null=True)),
                ('target_tag_name', models.CharField(blank=True, help_text='Name of the target Tag', max_length=500, null=True)),
                # New simplified fields
                ('target_id', models.PositiveIntegerField(null=True, help_text='ID of the target record')),
                ('target_name', models.CharField(max_length=500, null=True, help_text='Name of the target record')),
            ],
            options={
                'verbose_name': 'Unified Annotation',
                'verbose_name_plural': 'Unified Annotations',
                'ordering': ['source_ps', 'source_qu', 'start_offset'],
            },
        ),
        # Add indexes
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_ps', 'start_offset'], name='unified_ann_ps_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_qu', 'start_offset'], name='unified_ann_qu_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_tag', 'start_offset'], name='unified_ann_tag_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_ps_name', 'start_offset'], name='unified_ann_ps_n_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_qu_name', 'start_offset'], name='unified_ann_qu_n_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['source_tag_name', 'start_offset'], name='unified_ann_tag_n_start_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['target_type', 'target_id'], name='unified_ann_tgt_type_id_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['target_type', 'target_name'], name='unified_ann_tgt_type_name_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['annotation_type'], name='unified_ann_type_idx'),
        ),
        migrations.AddIndex(
            model_name='unifiedannotation',
            index=models.Index(fields=['created_at'], name='unified_ann_created_idx'),
        ),
    ]
