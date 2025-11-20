import json
import sys
import os
from collections import defaultdict
from lxml import etree
from greek_accent_normalization import normalize_grave_to_acute, generate_accent_variants

class GreekFormsUniqueTokensDatabase:
    def __init__(self, json_file='attested_forms_unique_tokens.json'):
        """Initialize the database from a JSON file."""
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                self.data = json.load(f)
            print(f"Loaded {len(self.data)} lemmas with {sum(len(forms) for forms in self.data.values())} total attested forms")
        except FileNotFoundError:
            print(f"Error: {json_file} not found. Please run mine command first.")
            sys.exit(1)
    
    def search_lemma(self, lemma):
        """Search for a specific lemma and return its attested forms."""
        if lemma in self.data:
            forms = self.data[lemma]
            print(f"Lemma: {lemma}")
            print(f"Number of attested forms: {len(forms)}")
            print("Attested forms:")
            for i, form in enumerate(forms, 1):
                print(f"  {i:2d}. {form}")
            return forms
        else:
            print(f"Lemma '{lemma}' not found in the database.")
            return []
    
    def search_by_form(self, form):
        """Search for lemmas that have a specific attested form."""
        matching_lemmas = []
        for lemma, forms in self.data.items():
            if form in forms:
                matching_lemmas.append(lemma)
        
        if matching_lemmas:
            print(f"Form '{form}' found in {len(matching_lemmas)} lemmas:")
            for lemma in matching_lemmas:
                print(f"  - {lemma}")
        else:
            print(f"Form '{form}' not found in the database.")
        
        return matching_lemmas
    
    def get_top_lemmas(self, n=10):
        """Get the top N lemmas by number of attested forms."""
        sorted_lemmas = sorted(self.data.items(), key=lambda x: len(x[1]), reverse=True)
        print(f"Top {n} lemmas by number of attested forms:")
        for i, (lemma, forms) in enumerate(sorted_lemmas[:n], 1):
            print(f"{i:2d}. {lemma}: {len(forms)} forms")
        return sorted_lemmas[:n]
    
    def export_lemma_to_csv(self, lemma, filename=None):
        """Export attested forms for a specific lemma to CSV."""
        if lemma not in self.data:
            print(f"Lemma '{lemma}' not found in the database.")
            return
        
        if filename is None:
            filename = f"{lemma}_attested_forms.csv"
        
        forms = self.data[lemma]
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("lemma,attested_form\n")
            for form in forms:
                f.write(f"{lemma},{form}\n")
        
        print(f"Exported {len(forms)} attested forms for '{lemma}' to {filename}")
    
    def get_statistics(self):
        """Get comprehensive statistics about the database."""
        total_lemmas = len(self.data)
        total_forms = sum(len(forms) for forms in self.data.values())
        avg_forms_per_lemma = total_forms / total_lemmas if total_lemmas > 0 else 0
        
        # Count lemmas by number of forms
        form_counts = defaultdict(int)
        for forms in self.data.values():
            form_counts[len(forms)] += 1
        
        print("=== Database Statistics (UniqueTokens) ===")
        print(f"Total unique lemmas: {total_lemmas:,}")
        print(f"Total attested forms: {total_forms:,}")
        print(f"Average forms per lemma: {avg_forms_per_lemma:.2f}")
        print(f"Most attested forms for a single lemma: {max(len(forms) for forms in self.data.values())}")
        print(f"Least attested forms for a single lemma: {min(len(forms) for forms in self.data.values())}")
        
        print("\n=== Distribution by number of forms ===")
        for form_count in sorted(form_counts.keys()):
            count = form_counts[form_count]
            percentage = (count / total_lemmas) * 100
            print(f"{form_count:2d} forms: {count:5d} lemmas ({percentage:5.1f}%)")
        
        return {
            'total_lemmas': total_lemmas,
            'total_forms': total_forms,
            'avg_forms_per_lemma': avg_forms_per_lemma,
            'form_distribution': dict(form_counts)
        }
    
    def mine_from_unique_tokens(self, force_regenerate=False):
        """Mine attested forms directly from uniqueTokens XML files."""
        output_file = 'attested_forms_unique_tokens.json'
        
        if os.path.exists(output_file) and not force_regenerate:
            print(f"Database already exists: {output_file}")
            print("Use force_regenerate=True to regenerate.")
            return
        
        # Path to the uniqueTokens folder (now local)
        repo_path = 'uniqueTokens/values/'
        
        if not os.path.exists(repo_path):
            print(f"Error: uniqueTokens folder not found at {repo_path}")
            print("Please make sure the uniqueTokens folder is in the project directory.")
            return
        
        # Use a defaultdict with set to automatically handle unique forms
        attested_forms = defaultdict(set)
        
        print("Starting to mine attested forms from uniqueTokens...")
        
        # Walk through all files in the directory
        for root, dirs, files in os.walk(repo_path):
            for filename in files:
                if filename.endswith('.xml'):
                    file_path = os.path.join(root, filename)
                    
                    try:
                        # Parse the XML file
                        tree = etree.parse(file_path)
                        
                        # Find all d elements (unique tokens)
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
        
        print(f"Mining complete. Found {len(attested_forms)} unique lemmas.")
        
        # Save the results to a JSON file
        attested_forms_list = {lemma: sorted(list(forms)) for lemma, forms in attested_forms.items()}
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(attested_forms_list, f, ensure_ascii=False, indent=2)
        
        print(f"Data saved to {output_file}")
        
        # Reload the data
        self.data = attested_forms_list
        print(f"Database reloaded with {len(self.data)} lemmas.")

def main():
    """Interactive command-line interface for the Greek forms uniqueTokens database."""
    if len(sys.argv) < 2:
        print("Usage: python greek_forms_unique_tokens_utils.py <command> [options]")
        print("\nCommands:")
        print("  mine [--force]           - Mine data from uniqueTokens (--force to regenerate)")
        print("  search <lemma>           - Search for a specific lemma")
        print("  form <attested_form>     - Search for lemmas containing a form")
        print("  top [n]                  - Show top N lemmas by form count (default: 10)")
        print("  stats                    - Show database statistics")
        print("  export <lemma> [file]    - Export lemma forms to CSV")
        return
    
    db = GreekFormsUniqueTokensDatabase()
    command = sys.argv[1].lower()
    
    if command == 'mine':
        force = '--force' in sys.argv
        db.mine_from_unique_tokens(force_regenerate=force)
    
    elif command == 'search' and len(sys.argv) >= 3:
        lemma = sys.argv[2]
        db.search_lemma(lemma)
    
    elif command == 'form' and len(sys.argv) >= 3:
        form = sys.argv[2]
        db.search_by_form(form)
    
    elif command == 'top':
        n = int(sys.argv[2]) if len(sys.argv) >= 3 else 10
        db.get_top_lemmas(n)
    
    elif command == 'stats':
        db.get_statistics()
    
    elif command == 'export' and len(sys.argv) >= 3:
        lemma = sys.argv[2]
        filename = sys.argv[3] if len(sys.argv) >= 4 else None
        db.export_lemma_to_csv(lemma, filename)
    
    else:
        print("Invalid command or missing arguments.")
        print("Use 'python greek_forms_unique_tokens_utils.py' for usage information.")

if __name__ == "__main__":
    main()
