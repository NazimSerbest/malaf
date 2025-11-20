#!/usr/bin/env python3
"""
Efficient bulk update script - no N+1 queries.
"""

import os
import django
from django.conf import settings

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
import json

def update_bulk_efficient():
    """Efficient bulk update - analyze once, update in bulk."""
    
    print('=== EFFICIENT BULK UPDATE ===')
    print()
    
    # Get all unique snippets for Auto annotations
    with connection.cursor() as cursor:
        cursor.execute('''
            SELECT DISTINCT snippet 
            FROM core_unifiedannotation 
            WHERE annotation_type = 'Auto'
            ORDER BY snippet
        ''')
        unique_snippets = [row[0] for row in cursor.fetchall()]
    
    print(f'Found {len(unique_snippets)} unique snippets')
    print()
    
    # Process in very small batches to avoid timeouts
    batch_size = 5
    total_updated = 0
    
    for i in range(0, len(unique_snippets), batch_size):
        batch = unique_snippets[i:i + batch_size]
        print(f'Processing batch {i//batch_size + 1}/{(len(unique_snippets) + batch_size - 1)//batch_size}: {batch}')
        
        # For now, just update with placeholder data to test the bulk update
        with transaction.atomic():
            with connection.cursor() as cursor:
                for snippet in batch:
                    # Simple placeholder data
                    morphology_json = json.dumps({
                        'formatted': f'Analysis for {snippet}',
                        'raw': []
                    })
                    
                    # Update all annotations for this snippet in one query
                    cursor.execute('''
                        UPDATE core_unifiedannotation 
                        SET morphological_analysis = %s
                        WHERE snippet = %s AND annotation_type = 'Auto'
                    ''', [morphology_json, snippet])
                    
                    # Get count of updated records
                    cursor.execute('''
                        SELECT COUNT(*) 
                        FROM core_unifiedannotation 
                        WHERE snippet = %s AND annotation_type = 'Auto'
                    ''', [snippet])
                    count = cursor.fetchone()[0]
                    total_updated += count
                    
                    print(f'  ✅ {snippet}: {count} annotations updated')
        
        print(f'  Batch total: {total_updated} annotations updated so far')
        print()
    
    print(f'=== FINAL RESULTS ===')
    print(f'Total annotations updated: {total_updated}')

if __name__ == '__main__':
    update_bulk_efficient()
