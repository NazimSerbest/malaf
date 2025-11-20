#!/usr/bin/env python3
import os
import json
import django
from django.conf import settings

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
from core.services.morpheus_service import morpheus_service

BATCH_SIZE_ANALYZE = 100
BATCH_SIZE_UPDATE = 100

print('=== BULK SET-BASED UPDATE START ===')

with connection.cursor() as cursor:
    # Speed pragmas for SQLite bulk writes
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA synchronous=OFF;")
    cursor.execute("PRAGMA temp_store=MEMORY;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    # Index to accelerate lookups
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_core_unified_snip_type ON core_unifiedannotation (snippet, annotation_type);")

# Fetch all unique snippets
with connection.cursor() as cursor:
    cursor.execute(
        """
        SELECT DISTINCT snippet
        FROM core_unifiedannotation
        WHERE annotation_type = 'Auto'
        ORDER BY snippet
        """
    )
    unique_snippets = [r[0] for r in cursor.fetchall()]

print(f"Unique snippets: {len(unique_snippets)}")

# Analyze all snippets first (fast, in memory)
results = {}
for i in range(0, len(unique_snippets), BATCH_SIZE_ANALYZE):
    chunk = unique_snippets[i:i+BATCH_SIZE_ANALYZE]
    for snippet in chunk:
        res = morpheus_service.analyze_greek_form(snippet)
        if not res.get('success'):
            results[snippet] = {
                'morphology_json': None,
                'ambiguity_json': None,
                'disambig_lemma': None,
            }
            continue
        # Store formatted morphology as JSON (pipe-separated string as JSON)
        formatted_morphology = res.get('formatted_morphology') or ''
        morphology_json = json.dumps(formatted_morphology) if formatted_morphology else None
        
        # Store ambiguity as JSON (pipe-separated lemmas as JSON string)
        formatted_disamb = res.get('formatted_disambiguation', {})
        ambiguity_json = None
        disambig_lemma = None
        if snippet in formatted_disamb:
            formatted_lemmas = formatted_disamb[snippet]
            if formatted_lemmas and '|' in formatted_lemmas:
                # Multiple lemmas - store as JSON with pipe-separated string
                ambiguity_json = json.dumps(formatted_lemmas)
            elif formatted_lemmas:
                # Single lemma - no ambiguity
                disambig_lemma = formatted_lemmas
        results[snippet] = {
            'morphology_json': morphology_json,
            'ambiguity_json': ambiguity_json,
            'disambig_lemma': disambig_lemma,
        }
    print(f"Analyzed {min(i+BATCH_SIZE_ANALYZE, len(unique_snippets))}/{len(unique_snippets)}")

print('Analysis complete, starting DB updates...')

# Update via temp table in batches
snippets = list(results.keys())
for i in range(0, len(snippets), BATCH_SIZE_UPDATE):
    chunk = snippets[i:i+BATCH_SIZE_UPDATE]
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS temp_updates;")
            cursor.execute(
                """
                CREATE TEMP TABLE temp_updates (
                    snippet TEXT PRIMARY KEY,
                    morphology_json TEXT,
                    ambiguity_json TEXT,
                    disambig_lemma TEXT
                );
                """
            )
            rows = [(
                s,
                results[s]['morphology_json'],
                results[s]['ambiguity_json'],
                results[s]['disambig_lemma'],
            ) for s in chunk]
            cursor.executemany(
                "INSERT INTO temp_updates (snippet, morphology_json, ambiguity_json, disambig_lemma) VALUES (?, ?, ?, ?);",
                rows,
            )
            cursor.execute(
                """
                UPDATE core_unifiedannotation AS c
                SET 
                    morphological_analysis = (SELECT t.morphology_json FROM temp_updates t WHERE t.snippet = c.snippet),
                    ambiguity = (SELECT t.ambiguity_json FROM temp_updates t WHERE t.snippet = c.snippet),
                    disambiguated_lemma = (SELECT t.disambig_lemma FROM temp_updates t WHERE t.snippet = c.snippet)
                WHERE c.annotation_type = 'Auto' AND c.snippet IN (SELECT snippet FROM temp_updates);
                """
            )
    print(f"Updated {min(i+BATCH_SIZE_UPDATE, len(snippets))}/{len(snippets)}")

print('=== BULK SET-BASED UPDATE DONE ===')
