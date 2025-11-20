#!/usr/bin/env python3
import os
import json
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
import betacode.conv

BATCH = 100

print('=== FIX AMBIGUITY BETACODE TO UNICODE ===')

with connection.cursor() as cursor:
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")

# Get all unique ambiguity values that contain Betacode
with connection.cursor() as cursor:
    cursor.execute(
        """
        SELECT DISTINCT ambiguity
        FROM core_unifiedannotation
        WHERE annotation_type='Auto' AND ambiguity IS NOT NULL
        ORDER BY ambiguity
        """
    )
    ambiguity_values = [r[0] for r in cursor.fetchall()]

print(f'Found {len(ambiguity_values)} unique ambiguity values to convert')

# Convert Betacode to Unicode for each ambiguity value
converted_map = {}
for ambig_json in ambiguity_values:
    try:
        # Parse the JSON string to get the pipe-separated lemmas
        ambig_string = json.loads(ambig_json)
        if ambig_string and '|' in ambig_string:
            # Split by pipe and convert each lemma from Betacode to Unicode
            lemmas = ambig_string.split(' | ')
            converted_lemmas = []
            for lemma in lemmas:
                try:
                    # Convert Betacode to Unicode
                    unicode_lemma = betacode.conv.beta_to_uni(lemma.strip())
                    converted_lemmas.append(unicode_lemma)
                except Exception as e:
                    # If conversion fails, keep original
                    print(f'Warning: Failed to convert "{lemma}": {e}')
                    converted_lemmas.append(lemma.strip())
            
            # Join back with pipe separator
            converted_string = ' | '.join(converted_lemmas)
            converted_map[ambig_json] = json.dumps(converted_string)
        else:
            # Single lemma or no pipe separator
            if ambig_string:
                try:
                    unicode_lemma = betacode.conv.beta_to_uni(ambig_string.strip())
                    converted_map[ambig_json] = json.dumps(unicode_lemma)
                except Exception as e:
                    print(f'Warning: Failed to convert single lemma "{ambig_string}": {e}')
                    converted_map[ambig_json] = ambig_json
            else:
                converted_map[ambig_json] = ambig_json
    except Exception as e:
        print(f'Error processing ambiguity value: {e}')
        converted_map[ambig_json] = ambig_json

print(f'Converted {len(converted_map)} ambiguity values')

# Update database in batches
conversion_pairs = list(converted_map.items())
for i in range(0, len(conversion_pairs), BATCH):
    batch = conversion_pairs[i:i+BATCH]
    
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS tmp_betacode_fix;")
            cursor.execute(
                """
                CREATE TEMP TABLE tmp_betacode_fix (
                    old_ambiguity TEXT PRIMARY KEY,
                    new_ambiguity TEXT
                );
                """
            )
            cursor.executemany(
                "INSERT INTO tmp_betacode_fix (old_ambiguity, new_ambiguity) VALUES (?, ?);",
                batch
            )
            cursor.execute(
                """
                UPDATE core_unifiedannotation AS c
                SET ambiguity = (SELECT t.new_ambiguity FROM tmp_betacode_fix t WHERE t.old_ambiguity = c.ambiguity)
                WHERE c.annotation_type='Auto' AND c.ambiguity IN (SELECT old_ambiguity FROM tmp_betacode_fix);
                """
            )
    
    print(f'Updated batch {i//BATCH + 1}/{(len(conversion_pairs) + BATCH - 1)//BATCH}')

print('=== BETACODE CONVERSION COMPLETE ===')
