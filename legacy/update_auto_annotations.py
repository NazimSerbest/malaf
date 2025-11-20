#!/usr/bin/env python3
"""
Script to update Auto annotations with Morpheus analysis data.
Processes unique snippets and updates ambiguity and morphological_analysis fields.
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

def update_auto_annotations():
    """Update all Auto annotations with Morpheus analysis data."""
    
    print('=== UPDATING AUTO ANNOTATIONS WITH MORPHEUS DATA ===')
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
    
    print(f'Found {len(unique_snippets)} unique snippets to analyze')
    print()
    
    # Process snippets in batches
    batch_size = 10
    processed_count = 0
    error_count = 0
    updated_annotations = 0
    
    for i in range(0, len(unique_snippets), batch_size):
        batch = unique_snippets[i:i + batch_size]
        print(f'Processing batch {i//batch_size + 1}/{(len(unique_snippets) + batch_size - 1)//batch_size}: {len(batch)} snippets')
        
        for snippet in batch:
            print(f'  Processing: {snippet}')
            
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
                    
                    # Update all annotations for this snippet
                    with transaction.atomic():
                        with connection.cursor() as cursor:
                            # Update morphological_analysis (store as JSON)
                            if formatted_morphology:
                                # Store the formatted morphology as a JSON object
                                morphology_json = {
                                    'formatted': formatted_morphology,
                                    'raw': result.get('analysis', [])
                                }
                                cursor.execute('''
                                    UPDATE core_unifiedannotation 
                                    SET morphological_analysis = %s
                                    WHERE snippet = %s AND annotation_type = 'Auto'
                                ''', [json.dumps(morphology_json), snippet])
                            
                            # Update ambiguity and disambiguated_lemma
                            if ambiguity_data:
                                cursor.execute('''
                                    UPDATE core_unifiedannotation 
                                    SET ambiguity = %s, disambiguated_lemma = NULL
                                    WHERE snippet = %s AND annotation_type = 'Auto'
                                ''', [json.dumps(ambiguity_data), snippet])
                            elif disambiguated_lemma:
                                cursor.execute('''
                                    UPDATE core_unifiedannotation 
                                    SET ambiguity = NULL, disambiguated_lemma = %s
                                    WHERE snippet = %s AND annotation_type = 'Auto'
                                ''', [disambiguated_lemma, snippet])
                            
                            # Get count of updated records
                            cursor.execute('''
                                SELECT COUNT(*) 
                                FROM core_unifiedannotation 
                                WHERE snippet = %s AND annotation_type = 'Auto'
                            ''', [snippet])
                            count = cursor.fetchone()[0]
                            updated_annotations += count
                    
                    print(f'    ✅ Updated {count} annotations')
                    processed_count += 1
                else:
                    error_msg = result.get('error', 'Unknown error')
                    print(f'    ❌ Analysis failed: {error_msg}')
                    error_count += 1
                    
            except Exception as e:
                print(f'    ❌ Error: {str(e)}')
                error_count += 1
        
        print(f'  Batch completed: {processed_count} successful, {error_count} errors')
        print(f'  Total annotations updated: {updated_annotations}')
        print()
        
        # Small delay to avoid overwhelming the system
        time.sleep(0.1)
    
    print(f'=== FINAL RESULTS ===')
    print(f'Processed snippets: {processed_count}')
    print(f'Errors: {error_count}')
    print(f'Total annotations updated: {updated_annotations}')
    print(f'Success rate: {processed_count/(processed_count + error_count)*100:.1f}%')

if __name__ == '__main__':
    update_auto_annotations()
