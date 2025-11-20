# Merge migration to resolve conflicting branches: 0100_add_parsing_options_index and 0101_add_user_activity_log
# Generated manually on 2025-11-19 12:15

import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0100_add_parsing_options_index'),
        ('core', '0101_add_user_activity_log'),
    ]

    operations = [
        # This merge migration combines the operations from both branches
        # The operations are already applied in the individual migrations
    ]
