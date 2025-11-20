#!/usr/bin/env python3
"""
Script to update database with pre-analyzed Morpheus data.
This script only does the database updates, assuming analysis is already done.
"""

import os
import django
from django.conf import settings

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'malaf.settings')
django.setup()

from django.db import connection, transaction
from core.services.morpheus_service import morpheus_service
import time
import json

def update_database_only():
    """Update database with Morpheus analysis - database only."""
    
    print('=== UPDATING DATABASE WITH MORPHEUS DATA ===')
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
    
    print(f'Found {len(unique_snippets)} unique snippets to process')
    print()
    
    # Process snippets in small batches
    batch_size = 10
    processed_count = 0
    error_count = 0
    updated_annotations = 0
    
    for i in range(0, len(unique_snippets), batch_size):
        batch = unique_snippets[i:i + batch_size]
        print(f'Processing batch {i//batch_size + 1}/{(len(unique_snippets) + batch_size - 1)//batch_size}: {len(batch)} snippets')
        
        with transaction.atomic():
            with connection.cursor() as cursor:
                for snippet in batch:
                    try:
                        # Analyze with Morpheus
                        result = morpheus_service.analyze_greek_form(snippet)
                        
                        if result['success']:
                            # Get formatted data
                            formatted_morphology = result.get('formatted_morphology', '')
                            formatted_disambiguation = result.get('formatted_disambiguation', {})
                            
                            # Prepare ambiguity data
                            ambiguity_data = None
                            disambiguated_lemma = None
                            
                            if snippet in formatted_disambiguation:
                                formatted_lemmas = formatted_disambiguation[snippet]
                                if formatted_lemmas and '|' in formatted_lemmas:
                                    # Multiple lemmas - ambiguous
                                    lemma_list = formatted_lemmas.split(' | ')
                                    ambiguity_data = {
                                        'lemmas': lemma_list,
                                        'formatted_lemmas': formatted_lemmas,
                                        'disambiguated_lemma': None
                                    }
                                elif formatted_lemmas:
                                    # Single lemma - unambiguous
                                    disambiguated_lemma = formatted_lemmas
                            
                            # Prepare morphology JSON
                            morphology_json = None
                            if formatted_morphology:
                                morphology_json = json.dumps({
                                    'formatted': formatted_morphology,
                                    'raw': result.get('analysis', [])
                                })
                            
                            # Prepare ambiguity JSON
                            ambiguity_json = None
                            if ambiguity_data:
                                ambiguity_json = json.dumps(ambiguity_data)
                            
                            # Single update query for this snippet
                            cursor.execute('''
                                UPDATE core_unifiedannotation 
                                SET morphological_analysis = %s,
                                    ambiguity = %s,
                                    disambiguated_lemma = %s
                                WHERE snippet = %s AND annotation_type = 'Auto'
                            ''', [
                                morphology_json,
                                ambiguity_json,
                                disambiguated_lemma,
                                snippet
                            ])
                            
                            # Get count of updated records
                            cursor.execute('''
                                SELECT COUNT(*) 
                                FROM core_unifiedannotation 
                                WHERE snippet = %s AND annotation_type = 'Auto'
                            ''', [snippet])
                            count = cursor.fetchone()[0]
                            updated_annotations += count
                            
                            print(f'  ✅ {snippet}: {count} annotations updated')
                            processed_count += 1
                        else:
                            error_msg = result.get('error', 'Unknown error')
                            print(f'  ❌ {snippet}: Analysis failed - {error_msg}')
                            error_count += 1
                            
                    except Exception as e:
                        print(f'  ❌ {snippet}: Error - {str(e)}')
                        error_count += 1
                
                print(f'  Batch completed: {processed_count} successful, {error_count} errors')
                print(f'  Total annotations updated: {updated_annotations}')
                print()
        
        # Small delay between batches
        time.sleep(0.5)
    
    print(f'=== FINAL RESULTS ===')
    print(f'Processed snippets: {processed_count}')
    print(f'Errors: {error_count}')
    print(f'Total annotations updated: {updated_annotations}')
    print(f'Success rate: {processed_count/(processed_count + error_count)*100:.1f}%')

if __name__ == '__main__':
    update_database_only()

