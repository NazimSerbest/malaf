# Generated migration for strategic composite indexes to improve filter performance
# Adds indexes for common author + title + date filter combinations

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0074_add_snippets_performance_indexes'),
    ]

    operations = [
        # High-value composite index: covers author + title + date queries (most common combination)
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(
                fields=['author', 'title', 'century_earliest_num'],
                name='ps_author_title_century_idx'
            ),
        ),

        # Medium-value index: author + date queries
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(
                fields=['author', 'century_earliest_num'],
                name='ps_author_century_idx'
            ),
        ),

        # Medium-value index: title + date queries
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(
                fields=['title', 'century_earliest_num'],
                name='ps_title_century_idx'
            ),
        ),

        # Optional covering index: includes ID to potentially eliminate table access
        # This allows the index to satisfy queries completely without hitting the table
        migrations.AddIndex(
            model_name='ps',
            index=models.Index(
                fields=['author', 'title', 'century_earliest_num', 'id'],
                name='ps_covering_filter_idx'
            ),
        ),
    ]
