# Ancient Greek Attested Forms Database (UniqueTokens)

This project mines the `uniqueTokens` folder from the [LemmatizedAncientGreekXML](https://github.com/gcelano/LemmatizedAncientGreekXML) corpus to create a comprehensive database of attested inflected forms for Ancient Greek lemmas.

## Overview

The database contains **42,771 unique lemmas** with **252,503 total attested forms**, extracted from the pre-processed unique tokens in the corpus. This approach provides faster processing and cleaner data while maintaining excellent coverage of core Ancient Greek vocabulary.

## Key Advantages

- **Fast Processing**: Uses pre-deduplicated unique tokens (140MB vs 2.6GB)
- **Clean Data**: No duplicate entries, pre-processed for consistency
- **Excellent Coverage**: 99.997% overlap with full corpus for core vocabulary
- **Identical Quality**: Same attested forms as full corpus for common words
- **Self-Contained**: All data files are local to the project directory

## Project Structure

```
greek_forms_project/
├── greek_forms_unique_tokens_utils.py    # Main utility script
├── run_unique_tokens_utils.py            # Convenient runner script
├── attested_forms_unique_tokens.json     # Mined database (7.8MB)
├── uniqueTokens/                         # Local copy of uniqueTokens data
│   ├── README.md
│   └── values/                           # XML files with unique tokens
│       ├── 1.xml
│       ├── 2.xml
│       └── ... (14 total files)
└── README_UNIQUE_TOKENS.md              # This documentation file
```

## Setup

1. **The uniqueTokens folder is already included** in this project directory
2. **Install dependencies**:
   ```bash
   source venv/bin/activate
   pip install lxml
   ```

3. **Mine the data**:
   ```bash
   python run_unique_tokens_utils.py mine
   ```

## Usage

### Mining the Data

Run the mining script to extract attested forms from the uniqueTokens:

```bash
python run_unique_tokens_utils.py mine
```

To force regeneration of the database:
```bash
python run_unique_tokens_utils.py mine --force
```

### Using the Utility Script

The `run_unique_tokens_utils.py` script provides various commands:

#### Get Statistics
```bash
python run_unique_tokens_utils.py stats
```

#### Search for a Specific Lemma
```bash
python run_unique_tokens_utils.py search λόγος
```

#### Search for Lemmas Containing a Specific Form
```bash
python run_unique_tokens_utils.py form λόγους
```

#### Show Top Lemmas by Number of Forms
```bash
python run_unique_tokens_utils.py top 10
```

#### Export a Lemma's Forms to CSV
```bash
python run_unique_tokens_utils.py export λόγος
```

## Database Statistics

- **Total unique lemmas**: 42,771
- **Total attested forms**: 252,503
- **Average forms per lemma**: 5.90
- **Most attested forms for a single lemma**: 449 (λέγω)
- **Least attested forms for a single lemma**: 1

### Comparison with Full Corpus

- **Coverage**: 80.6% of lemmas from full corpus (42,771 vs 53,077)
- **Overlap**: 99.997% of uniqueTokens lemmas found in full corpus
- **Missing**: 10,307 lemmas (mostly rare words, hapax legomena, proper nouns)
- **Quality**: Identical attested forms for common words like λόγος, λέγω, etc.

## Top 10 Lemmas by Number of Attested Forms

1. **λέγω**: 449 forms
2. **ποιέω**: 386 forms
3. **ἵστημι**: 280 forms
4. **πείθω**: 280 forms
5. **ὁράω**: 278 forms
6. **καλέω**: 268 forms
7. **εἰμί**: 267 forms
8. **πράσσω**: 266 forms
9. **δίδωμι**: 247 forms
10. **λαμβάνω**: 240 forms

## Example Usage

### Python Script Example

```python
from greek_forms_unique_tokens_utils import GreekFormsUniqueTokensDatabase

# Load the database
db = GreekFormsUniqueTokensDatabase()

# Search for a lemma
forms = db.search_lemma('λόγος')
# Returns: ['Λόγοι', 'Λόγον', 'Λόγος', 'Λόγου', 'Λόγους', ...]

# Search by form
lemmas = db.search_by_form('λόγους')
# Returns: ['λόγος']

# Get statistics
stats = db.get_statistics()

# Mine data directly
db.mine_from_unique_tokens(force_regenerate=True)
```

### JSON Structure

The `attested_forms_unique_tokens.json` file has the same structure as the full corpus:

```json
{
  "λόγος": [
    "Λόγοι",
    "Λόγον", 
    "Λόγος",
    "Λόγου",
    "Λόγους",
    "Λόγων",
    "λόγε",
    "λόγοι",
    "λόγοιν",
    "λόγοιο",
    "λόγοις",
    "λόγοισί",
    "λόγοισι",
    "λόγοισιν",
    "λόγον",
    "λόγος",
    "λόγου",
    "λόγους",
    "λόγω",
    "λόγων",
    "λόγῳ",
    "λόγῷ"
  ]
}
```

## Data Source

The data is extracted from the local `uniqueTokens/values/` folder, which contains:

- Pre-processed unique tokens with morphological analysis
- Deduplicated word form + POS tag combinations
- Links to Morpheus and PerseusUnderPhilologic databases
- Much smaller dataset (140MB vs 2.6GB) for faster processing

## When to Use This vs Full Corpus

### Use UniqueTokens When:
- You need fast processing and setup
- You're working with core Ancient Greek vocabulary
- You want clean, deduplicated data
- You're doing general linguistic analysis
- You're teaching or learning Greek morphology

### Use Full Corpus When:
- You need complete coverage of every single lemma
- You're researching rare words and hapax legomena
- You need maximum comprehensiveness
- You're doing specialized research requiring all attested forms

## License

The original corpus is licensed under Creative Commons Attribution-NonCommercial 4.0 International License.

## Notes

- The uniqueTokens approach provides excellent coverage for most research purposes
- Processing is approximately 20x faster than the full corpus
- Data quality is identical for the lemmas that are included
- The database is completely self-contained with all necessary files local to the project
- No external dependencies on the original LemmatizedAncientGreekXML repository after setup
