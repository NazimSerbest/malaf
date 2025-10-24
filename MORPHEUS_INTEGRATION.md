# Morpheus Integration for Malaf

This document describes the integration of the Morpheus morphological analysis engine into the Malaf project, replacing the current XML-based tokenize system with a comprehensive morphological analysis system that generates all possible inflected forms.

## Overview

The current Tokenize (Greek) button uses a system that consults XML files in `/greek_forms_project/uniqueTokens` to provide only attested forms from existing corpora. The new Morpheus integration provides:

1. **All Possible Forms**: Generates all possible inflected forms for a given lemma, not just attested ones
2. **Latin Support**: Full support for Latin morphological analysis
3. **Disambiguation**: Handles cases where tokens correspond to multiple lemmas
4. **Enhanced Analysis**: Provides detailed morphological information

## Architecture

### Components

1. **MorpheusService** (`core/services/morpheus_service.py`)
   - Main service class for interfacing with Morpheus
   - Handles Greek and Latin analysis
   - Manages disambiguation and morphological analysis

2. **Morpheus Views** (`core/admin/views/morpheus_tokenize_views.py`)
   - Django views for Greek and Latin tokenization
   - Status checking endpoint
   - Error handling and response formatting

3. **Frontend Integration** (`core/static/admin/js/morpheus_tokenize.js`)
   - Enhanced JavaScript functionality
   - Disambiguation modal support
   - Improved user experience

4. **Configuration** (`malaf/settings_morpheus.py`)
   - Morpheus-specific settings
   - Path configuration
   - Feature toggles

## Installation

### Prerequisites

- Python 3.8+
- Django 3.2+
- System requirements: `make`, `gcc`, `flex`
- For macOS: Xcode command line tools

### Automated Installation

Run the setup script:

```bash
./setup_morpheus.sh
```

This script will:
1. Download and compile Morpheus
2. Build Greek and Latin stemlibs
3. Install to `/opt/morpheus`
4. Create configuration files

### Manual Installation

1. **Download Morpheus**:
   ```bash
   git clone https://github.com/perseids-tools/morpheus.git
   cd morpheus
   ```

2. **Build Morpheus**:
   ```bash
   cd src/
   make clean
   CFLAGS='-std=gnu89 -Wno-return-type -Wno-implicit-function-declaration' make LOADLIBES='-ll'
   make install
   ```

3. **Build Stemlibs**:
   ```bash
   cd ../stemlib/Greek/
   make clean
   PATH="$PATH:../../bin" MORPHLIB='..' make
   PATH="$PATH:../../bin" MORPHLIB='..' make
   
   cd ../Latin/
   make clean
   PATH="$PATH:../../bin" MORPHLIB='..' make
   PATH="$PATH:../../bin" MORPHLIB='..' make
   ```

### Configuration

Add to your Django `settings.py`:

```python
# Morpheus Configuration
MORPHEUS_PATH = '/opt/morpheus'
MORPHEUS_BIN = '/opt/morpheus/bin/cruncher'
MORPHEUS_LIB = '/opt/morpheus/stemlib'

# Enable features
MORPHEUS_ENABLED = True
MORPHEUS_GREEK_ENABLED = True
MORPHEUS_LATIN_ENABLED = True
MORPHEUS_DISAMBIGUATION_ENABLED = True

# Timeout settings
MORPHEUS_TIMEOUT = 30
MORPHEUS_MAX_FORMS = 1000
```

## Usage

### Greek Tokenization

The Greek tokenize button now uses Morpheus to generate all possible forms:

```javascript
// Frontend usage
const result = await window.morpheusTokenize.tokenizeGreek('λόγος');
console.log(result.tokens); // All possible inflected forms
console.log(result.disambiguation); // Forms with multiple lemmas
```

### Latin Tokenization

New Latin tokenize functionality:

```javascript
// Frontend usage
const result = await window.morpheusTokenize.tokenizeLatin('cactus');
console.log(result.tokens); // All possible inflected forms
```

### Disambiguation

When a form corresponds to multiple lemmas, the system stores all possible lemmas in the annotation's ambiguity field:

```javascript
// Ambiguity information is automatically stored in the annotation
// No user interaction required during tokenization
// Disambiguation can be handled later via API endpoints
```

## API Endpoints

### Greek Tokenization
- **URL**: `/admin/semi/tokenize-greek/`
- **Method**: POST
- **Body**: `{"lemma": "λόγος"}`
- **Response**: 
  ```json
  {
    "success": true,
    "tokens": ["λόγος", "λόγου", "λόγῳ", ...],
    "count": 25,
    "disambiguation": {
      "λόγος": ["λόγος", "λέγω"]
    },
    "analysis": [...],
    "source": "morpheus"
  }
  ```

### Latin Tokenization
- **URL**: `/admin/semi/tokenize-latin/`
- **Method**: POST
- **Body**: `{"lemma": "cactus"}`
- **Response**: Similar to Greek endpoint

### Status Check
- **URL**: `/admin/auto/morpheus-status/`
- **Method**: GET
- **Response**:
  ```json
  {
    "success": true,
    "morpheus_available": true,
    "available_languages": ["greek", "latin"],
    "morpheus_path": "/opt/morpheus"
  }
  ```

### Disambiguation Endpoints

#### Get Ambiguous Annotations
- **URL**: `/admin/disambiguation/ambiguous/`
- **Method**: GET
- **Query Parameters**: `ps_id` (optional), `limit` (default: 100)
- **Response**:
  ```json
  {
    "success": true,
    "annotations": [
      {
        "id": 123,
        "snippet": "λόγος",
        "source_name": "PS Record 1",
        "target_name": "Tag Name",
        "ambiguity": {
          "lemmas": ["λόγος", "λέγω"],
          "disambiguated_lemma": null
        },
        "morphological_analysis": {...}
      }
    ],
    "count": 1
  }
  ```

#### Disambiguate Single Annotation
- **URL**: `/admin/disambiguation/disambiguate/`
- **Method**: POST
- **Body**: `{"annotation_id": 123, "selected_lemma": "λόγος"}`
- **Response**:
  ```json
  {
    "success": true,
    "annotation_id": 123,
    "disambiguated_lemma": "λόγος"
  }
  ```

#### Batch Disambiguate
- **URL**: `/admin/disambiguation/batch-disambiguate/`
- **Method**: POST
- **Body**: `{"disambiguations": [{"annotation_id": 123, "selected_lemma": "λόγος"}]}`
- **Response**:
  ```json
  {
    "success": true,
    "successful": 1,
    "failed": 0,
    "errors": []
  }
  ```

#### Disambiguation Statistics
- **URL**: `/admin/disambiguation/stats/`
- **Method**: GET
- **Response**:
  ```json
  {
    "success": true,
    "total_ambiguous": 150,
    "ambiguous_by_ps": [...],
    "ambiguous_by_tag": [...]
  }
  ```

## Features

### 1. All Possible Forms
Unlike the previous system that only provided attested forms, Morpheus generates all theoretically possible inflected forms for a given lemma.

### 2. Disambiguation Support
When a token corresponds to multiple lemmas, the system:
- Stores all possible lemmas in the annotation's `ambiguity` field
- Provides APIs for viewing and resolving ambiguous annotations
- Supports batch disambiguation for efficient processing
- Enables automated disambiguation systems to process ambiguous annotations later

### 3. Morphological Analysis
Each form includes detailed morphological information:
- Part of speech
- Case, number, gender
- Tense, mood, voice (for verbs)
- Stem information

### 4. Latin Support
Full support for Latin morphological analysis, enabling the Tokenize (Latin) button.

## Migration from XML System

The new system is designed to be backward compatible:

1. **Gradual Migration**: Both systems can coexist during transition
2. **Fallback Support**: If Morpheus is unavailable, the system can fall back to the XML system
3. **Configuration**: Easy to switch between systems via settings

## Performance Considerations

### Optimization
- **Caching**: Morpheus results can be cached for frequently used lemmas
- **Batch Processing**: Multiple lemmas can be processed in batch
- **Timeout Handling**: Configurable timeouts prevent hanging requests

### Resource Usage
- **Memory**: Morpheus uses minimal memory
- **CPU**: Analysis is CPU-intensive but fast for individual lemmas
- **Storage**: Stemlibs require ~100MB storage

## Troubleshooting

### Common Issues

1. **Morpheus Not Found**
   ```
   Error: Morpheus morphological analysis engine is not available
   ```
   **Solution**: Run `./setup_morpheus.sh` or check `MORPHEUS_PATH` setting

2. **Permission Denied**
   ```
   Error: Permission denied accessing Morpheus binary
   ```
   **Solution**: Check file permissions on Morpheus installation

3. **Stemlib Not Found**
   ```
   Error: Morpheus stemlib not found
   ```
   **Solution**: Ensure stemlibs are properly built and installed

### Testing

Test Morpheus installation:

```bash
# Test Greek
export MORPHLIB='/opt/morpheus/stemlib'
echo 'λόγος' | /opt/morpheus/bin/cruncher -S -n

# Test Latin
echo 'cactus' | /opt/morpheus/bin/cruncher -L -S -n
```

## Future Enhancements

### Planned Features
1. **Caching Layer**: Redis-based caching for frequently used lemmas
2. **Batch Processing**: Process multiple lemmas simultaneously
3. **Custom Dictionaries**: Support for custom morphological dictionaries
4. **API Rate Limiting**: Prevent abuse of the tokenize endpoints

### Integration Opportunities
1. **Machine Learning**: Use ML models for improved disambiguation
2. **Corpus Integration**: Combine with existing corpus data
3. **Visualization**: Enhanced morphological analysis visualization

## Support

For issues related to:
- **Morpheus Installation**: Check the setup script and system requirements
- **Django Integration**: Review the service and view implementations
- **Frontend Issues**: Check the JavaScript console for errors

## License

Morpheus is licensed under MPL-2.0. See the [Morpheus repository](https://github.com/perseids-tools/morpheus) for details.
