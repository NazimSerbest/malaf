#!/usr/bin/env python
import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
sys.path.insert(0, os.path.dirname(__file__))
django.setup()

from django.db import connection

# Check indexes on unifiedannotation table
with connection.cursor() as cursor:
    cursor.execute("PRAGMA index_list(core_unifiedannotation)")
    indexes = cursor.fetchall()

print("Indexes on core_unifiedannotation:")
for idx in indexes:
    print(f"  {idx}")

# Check index details
print("\nIndex details:")
for idx in indexes:
    idx_name = idx[1]
    with connection.cursor() as cursor:
        cursor.execute(f"PRAGMA index_info({idx_name})")
        columns = cursor.fetchall()
        if columns:
            cols = [col[2] for col in columns]
            print(f"  {idx_name}: {cols}")
