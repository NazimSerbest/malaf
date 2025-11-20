#!/usr/bin/env python3
import os
import json
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
from core.services.morpheus_service import morpheus_service

BATCH = 100

print('=== FIX AMBIGUITY TO UNICODE (PIPE-SEP JSON) ===')

with connection.cursor() as cursor:
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")

# Get unique snippets with ambiguity not null
with connection.cursor() as cursor:
    cursor.execute(
        """
        SELECT DISTINCT snippet
        FROM core_unifiedannotation
        WHERE annotation_type='Auto' AND ambiguity IS NOT NULL
        ORDER BY snippet
        """
    )
    snippets = [r[0] for r in cursor.fetchall()]

print(f'Target snippets: {len(snippets)}')

updates = {}
for i in range(0, len(snippets), BATCH):
    chunk = snippets[i:i+BATCH]
    for s in chunk:
        res = morpheus_service.analyze_greek_form(s)
        if not res.get('success'):
            continue
        formatted_disamb = res.get('formatted_disambiguation', {})
        if s in formatted_disamb and formatted_disamb[s]:
            # Already Unicode from service; store as JSON string
            updates[s] = json.dumps(formatted_disamb[s])
    print(f'Analyzed {min(i+BATCH, len(snippets))}/{len(snippets)}')

print('Updating database...')
keys = list(updates.keys())
for i in range(0, len(keys), BATCH):
    chunk = keys[i:i+BATCH]
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS tmp_fix;")
            cursor.execute(
                """
                CREATE TEMP TABLE tmp_fix (
                    snippet TEXT PRIMARY KEY,
                    ambiguity_json TEXT
                );
                """
            )
            cursor.executemany(
                "INSERT INTO tmp_fix (snippet, ambiguity_json) VALUES (?, ?);",
                [(s, updates[s]) for s in chunk]
            )
            cursor.execute(
                """
                UPDATE core_unifiedannotation AS c
                SET ambiguity = (SELECT t.ambiguity_json FROM tmp_fix t WHERE t.snippet=c.snippet)
                WHERE c.annotation_type='Auto' AND c.snippet IN (SELECT snippet FROM tmp_fix);
                """
            )
    print(f'Updated {min(i+BATCH, len(keys))}/{len(keys)}')

print('=== DONE ===')
