#!/usr/bin/env python3
"""
Optimized script to update Auto annotations with Morpheus analysis data.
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

def update_auto_annotations_optimized():
    """Update all Auto annotations with Morpheus analysis data - optimized version."""
    
    print('=== UPDATING AUTO ANNOTATIONS WITH MORPHEUS DATA (OPTIMIZED) ===')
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
    
    # Process snippets in larger batches and collect updates
    batch_size = 50  # Larger batch size
    processed_count = 0
    error_count = 0
    updated_annotations = 0
    
    # Process all snippets first, then batch update
    snippet_data = {}
    
    for i, snippet in enumerate(unique_snippets):
        print(f'Analyzing {i+1}/{len(unique_snippets)}: {snippet}')
        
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
                
                # Store data for batch update
                snippet_data[snippet] = {
                    'morphology': formatted_morphology,
                    'ambiguity': ambiguity_data,
                    'disambiguated_lemma': disambiguated_lemma,
                    'raw_analysis': result.get('analysis', [])
                }
                
                processed_count += 1
            else:
                error_msg = result.get('error', 'Unknown error')
                print(f'  ❌ Analysis failed: {error_msg}')
                error_count += 1
                
        except Exception as e:
            print(f'  ❌ Error: {str(e)}')
            error_count += 1
        
        # Small delay to avoid overwhelming the system
        if i % 10 == 0:
            time.sleep(0.1)
    
    print(f'\nAnalysis completed: {processed_count} successful, {error_count} errors')
    print(f'Now updating database with {len(snippet_data)} snippets...')
    print()
    
    # Batch update the database
    update_batch_size = 20
    snippet_list = list(snippet_data.keys())
    
    for i in range(0, len(snippet_list), update_batch_size):
        batch = snippet_list[i:i + update_batch_size]
        print(f'Updating batch {i//update_batch_size + 1}/{(len(snippet_list) + update_batch_size - 1)//update_batch_size}: {len(batch)} snippets')
        
        with transaction.atomic():
            with connection.cursor() as cursor:
                for snippet in batch:
                    data = snippet_data[snippet]
                    
                    # Prepare morphology JSON
                    morphology_json = None
                    if data['morphology']:
                        morphology_json = json.dumps({
                            'formatted': data['morphology'],
                            'raw': data['raw_analysis']
                        })
                    
                    # Prepare ambiguity JSON
                    ambiguity_json = None
                    if data['ambiguity']:
                        ambiguity_json = json.dumps(data['ambiguity'])
                    
                    # Single update query for each snippet
                    cursor.execute('''
                        UPDATE core_unifiedannotation 
                        SET morphological_analysis = %s,
                            ambiguity = %s,
                            disambiguated_lemma = %s
                        WHERE snippet = %s AND annotation_type = 'Auto'
                    ''', [
                        morphology_json,
                        ambiguity_json,
                        data['disambiguated_lemma'],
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
                
                print(f'  ✅ Updated {len(batch)} snippets, {updated_annotations} total annotations')
        
        # Small delay between batches
        time.sleep(0.1)
    
    print(f'\n=== FINAL RESULTS ===')
    print(f'Processed snippets: {processed_count}')
    print(f'Errors: {error_count}')
    print(f'Total annotations updated: {updated_annotations}')
    print(f'Success rate: {processed_count/(processed_count + error_count)*100:.1f}%')

if __name__ == '__main__':
    update_auto_annotations_optimized()

