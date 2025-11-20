import os
from lxml import etree
from collections import defaultdict
import json
from greek_accent_normalization import normalize_grave_to_acute, generate_accent_variants

# Path to the uniqueTokens folder (relative to greek_forms_project directory)
repo_path = 'uniqueTokens/values/'

# Use a defaultdict with set to automatically handle unique forms
attested_forms = defaultdict(set)



# Walk through all files in the directory
for root, dirs, files in os.walk(repo_path):
    for filename in files:
        if filename.endswith('.xml'):
            file_path = os.path.join(root, filename)
            
            try:
                # Parse the XML file
                tree = etree.parse(file_path)
                
                # Find all d elements (unique tokens)
                # The structure is <d v="POS-tag#word-form"><f>word-form</f><e>lemma</e><l r="POS-tag">lemma</l></d>
                tokens = tree.xpath('//d')
                
                for token in tokens:
                    # Get the word form from the f element
                    form_element = token.find('f')
                    if form_element is None or not form_element.text:
                        continue
                    
                    form = form_element.text.strip()
                    
                    # Extract lemmas from e and l elements
                    lemmas = set()
                    
                    # Get e elements (Morpheus lemmas)
                    for e in token.findall('e'):
                        if e.text:
                            lemmas.add(e.text.strip())
                    
                    # Get l elements (PerseusUnderPhilologic lemmas)
                    for l in token.findall('l'):
                        if l.text:
                            lemmas.add(l.text.strip())
                    
                    # Add the attested form to the set for each lemma
                    # If the form has lemmas, add it normally
                    if form and lemmas:
                        for lemma in lemmas:
                            attested_forms[lemma].add(form)
                            # Also generate and add accent variants
                            # This ensures grave-accented forms are linked to lemmas
                            variants = generate_accent_variants(form)
                            for variant in variants:
                                if variant != form:  # Don't duplicate the original
                                    attested_forms[lemma].add(variant)

            except etree.XMLSyntaxError as e:
                print(f"Warning: Could not parse {filename}. Error: {e}. Skipping.")
            except Exception as e:
                print(f"Warning: Error processing {filename}. Error: {e}. Skipping.")
        



# Save the results to a JSON file so you don't have to parse again
output_filename = 'attested_forms_unique_tokens.json'
# We need to convert sets to lists for JSON serialization
attested_forms_list = {lemma: sorted(list(forms)) for lemma, forms in attested_forms.items()}

with open(output_filename, 'w', encoding='utf-8') as f:
    json.dump(attested_forms_list, f, ensure_ascii=False, indent=2)



# Example of how to use your new data

if 'κάθαρσις' in attested_forms_list:
    print("Attested forms for 'κάθαρσις':")
    print(attested_forms_list['κάθαρσις'])
else:
    print("'κάθαρσις' not found in database")

if 'λόγος' in attested_forms_list:
    print("\nAttested forms for 'λόγος':")
    print(attested_forms_list['λόγος'])
else:
    print("'λόγος' not found in database")


# Print some statistics

print(f"Total unique lemmas: {len(attested_forms_list)}")
print(f"Total attested forms: {sum(len(forms) for forms in attested_forms_list.values())}")

# Show some examples of lemmas with many attested forms

sorted_lemmas = sorted(attested_forms_list.items(), key=lambda x: len(x[1]), reverse=True)
for i, (lemma, forms) in enumerate(sorted_lemmas[:10]):
    print(f"{i+1}. {lemma}: {len(forms)} forms")

# Compare with original if it exists
original_file = 'attested_forms.json'
if os.path.exists(original_file):
    
    with open(original_file, 'r', encoding='utf-8') as f:
        original_data = json.load(f)
    
    
    
    original_total_forms = sum(len(forms) for forms in original_data.values())
    unique_tokens_total_forms = sum(len(forms) for forms in attested_forms_list.values())
    
    
    # Check overlap
    original_lemmas = set(original_data.keys())
    unique_tokens_lemmas = set(attested_forms_list.keys())
    
    overlap = original_lemmas.intersection(unique_tokens_lemmas)
    only_in_original = original_lemmas - unique_tokens_lemmas
    only_in_unique_tokens = unique_tokens_lemmas - original_lemmas
    
    
    
    if only_in_original:
        pass  # placeholder
    if only_in_unique_tokens:
        pass  # placeholder

    
    # Compare specific lemmas
    test_lemmas = ['λόγος', 'λέγω', 'εἰμί', 'ποιέω']
    
    for lemma in test_lemmas:
        original_forms = original_data.get(lemma, [])
        unique_tokens_forms = attested_forms_list.get(lemma, [])
        
        if original_forms and unique_tokens_forms:
            original_set = set(original_forms)
            unique_tokens_set = set(unique_tokens_forms)
            missing_in_unique_tokens = original_set - unique_tokens_set
            extra_in_unique_tokens = unique_tokens_set - original_set
            if missing_in_unique_tokens:
                pass  # placeholder
            if extra_in_unique_tokens:
                pass  # placeholder


# Add database schema query at the end


import sqlite3
import os

# Get the path to the database file
db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'db.sqlite3')

if os.path.exists(db_path):
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Query the Tag table schema
        cursor.execute("PRAGMA table_info(core_tag)")
        columns = cursor.fetchall()
        
        
        
        for col in columns:
            cid, name, type_name, not_null, default_value, pk = col
            print(f"{name:<15} {type_name:<15} {'YES' if not_null else 'NO':<8} {str(default_value):<10} {'YES' if pk else 'NO':<12}")
        
        # Also show table names to confirm
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%tag%'")
        tag_tables = cursor.fetchall()
        print(f"\nTables containing 'tag': {[table[0] for table in tag_tables]}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error querying database: {e}")
else:
    print(f"Database file not found at: {db_path}")
