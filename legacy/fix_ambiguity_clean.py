#!/usr/bin/env python3
import os
import json
import django
import re

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
import betacode.conv

BATCH = 100

print('=== CLEAN AMBIGUITY BETACODE ARTIFACTS ===')

def clean_lemma(lemma):
    """Clean a single lemma from Betacode artifacts"""
    # Remove common Betacode artifacts
    lemma = lemma.strip()
    
    # Remove trailing dashes and slashes
    lemma = re.sub(r'[—\-/]+$', '', lemma)
    lemma = re.sub(r'^[—\-/]+', '', lemma)
    
    # Remove internal artifacts
    lemma = re.sub(r'[—\-/]+', '', lemma)
    
    # If empty after cleaning, return original
    if not lemma:
        return lemma
    
    # Try to convert from Betacode to Unicode
    try:
        unicode_lemma = betacode.conv.beta_to_uni(lemma)
        return unicode_lemma
    except:
        # If conversion fails, return cleaned version
        return lemma

with connection.cursor() as cursor:
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")

# Get all unique ambiguity values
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

print(f'Found {len(ambiguity_values)} unique ambiguity values to clean')

# Clean each ambiguity value
converted_map = {}
for ambig_json in ambiguity_values:
    try:
        ambig_string = json.loads(ambig_json)
        if ambig_string and '|' in ambig_string:
            # Split by pipe and clean each lemma
            lemmas = ambig_string.split(' | ')
            cleaned_lemmas = []
            for lemma in lemmas:
                cleaned = clean_lemma(lemma)
                if cleaned:  # Only add non-empty lemmas
                    cleaned_lemmas.append(cleaned)
            
            # Remove duplicates while preserving order
            unique_lemmas = []
            for lemma in cleaned_lemmas:
                if lemma not in unique_lemmas:
                    unique_lemmas.append(lemma)
            
            if unique_lemmas:
                converted_string = ' | '.join(unique_lemmas)
                converted_map[ambig_json] = json.dumps(converted_string)
            else:
                # If no valid lemmas remain, set to null
                converted_map[ambig_json] = None
        else:
            # Single lemma
            if ambig_string:
                cleaned = clean_lemma(ambig_string)
                if cleaned:
                    converted_map[ambig_json] = json.dumps(cleaned)
                else:
                    converted_map[ambig_json] = None
            else:
                converted_map[ambig_json] = None
    except Exception as e:
        print(f'Error processing ambiguity value: {e}')
        converted_map[ambig_json] = ambig_json

print(f'Cleaned {len(converted_map)} ambiguity values')

# Update database in batches
conversion_pairs = [(old, new) for old, new in converted_map.items()]
for i in range(0, len(conversion_pairs), BATCH):
    batch = conversion_pairs[i:i+BATCH]
    
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS tmp_clean_fix;")
            cursor.execute(
                """
                CREATE TEMP TABLE tmp_clean_fix (
                    old_ambiguity TEXT PRIMARY KEY,
                    new_ambiguity TEXT
                );
                """
            )
            cursor.executemany(
                "INSERT INTO tmp_clean_fix (old_ambiguity, new_ambiguity) VALUES (?, ?);",
                batch
            )
            cursor.execute(
                """
                UPDATE core_unifiedannotation AS c
                SET ambiguity = (SELECT t.new_ambiguity FROM tmp_clean_fix t WHERE t.old_ambiguity = c.ambiguity)
                WHERE c.annotation_type='Auto' AND c.ambiguity IN (SELECT old_ambiguity FROM tmp_clean_fix);
                """
            )
    
    print(f'Updated batch {i//BATCH + 1}/{(len(conversion_pairs) + BATCH - 1)//BATCH}')

print('=== CLEANING COMPLETE ===')
