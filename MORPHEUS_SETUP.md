# Morpheus Setup and Configuration

This document explains the Morpheus morphological analysis integration in Malaf.

## What is Morpheus?

Morpheus is a morphological parsing tool for Ancient Greek and Latin text, originally developed as part of the Perseus Project. It provides comprehensive morphological analysis and can generate all possible inflected forms for given lemmas.

**License:** MPL-2.0 (Mozilla Public License 2.0)  
**Repository:** [perseids-tools/morpheus](https://github.com/perseids-tools/morpheus)

## Directory Structure (Consolidated in v0.4)

```
morpheus/
├── bin/
│   └── cruncher       # Main Morpheus binary for analysis
└── stemlib/
    ├── Greek/         # Greek morphological stem library
    │   ├── stemtype.table
    │   ├── steminfl.table
    │   └── ... (additional files)
    └── Latin/         # Latin morphological stem library
        ├── stemtype.table
        ├── steminfl.table
        └── ... (additional files)
```

**Size:** ~26MB total
- Binary: ~203KB
- Stem libraries: ~26MB (Greek + Latin combined)

## Configuration

### Environment Variables

Morpheus paths are configurable via environment variables or Django settings:

```bash
# Main Morpheus directory
MORPHEUS_PATH=/path/to/morpheus

# Binary location (auto-constructed from MORPHEUS_PATH if not set)
MORPHEUS_BIN=/path/to/morpheus/bin/cruncher

# Stem library location (auto-constructed from MORPHEUS_PATH if not set)
MORPHEUS_LIB=/path/to/morpheus/stemlib
```

### Django Settings

In `malaf/settings.py`:

```python
from pathlib import Path

# Morpheus Configuration
MORPHEUS_PATH = os.environ.get('MORPHEUS_PATH', str(Path(BASE_DIR) / 'morpheus'))
MORPHEUS_BIN = os.environ.get('MORPHEUS_BIN', str(Path(MORPHEUS_PATH) / 'bin' / 'cruncher'))
MORPHEUS_LIB = os.environ.get('MORPHEUS_LIB', str(Path(MORPHEUS_PATH) / 'stemlib'))
```

### Docker Configuration

In Docker containers, Morpheus is automatically configured:

```dockerfile
# Set in Dockerfile
ENV MORPHEUS_PATH=/app/morpheus
ENV MORPHEUS_BIN=/app/morpheus/bin/cruncher
ENV MORPHEUS_LIB=/app/morpheus/stemlib
```

## Setup Methods

### Method 1: Docker (Recommended)

Morpheus is automatically included in Docker images:

```bash
# Build image (includes Morpheus)
docker build -t malaf:latest .

# Or use docker-compose
docker-compose -f docker-compose.prod.yml up --build
```

**No manual setup needed!** Morpheus is ready to use in Docker containers.

### Method 2: Local Development

For local development, use the included `setup_morpheus.sh` script:

```bash
# Run setup script (requires sudo for installation to /opt/morpheus)
./setup_morpheus.sh

# Or specify custom location
INSTALL_DIR=/custom/path ./setup_morpheus.sh
```

**Requirements:**
- Make
- GCC
- Flex
- Wget or curl

**Installation locations:**
- macOS: `/opt/morpheus` (default)
- Linux: `/opt/morpheus` (default)
- Docker: `/app/morpheus` (automatic)

### Method 3: Manual Compilation

If you need to compile Morpheus manually:

```bash
# 1. Download Morpheus
wget https://github.com/perseids-tools/morpheus/archive/refs/tags/v1.0.4.tar.gz
tar -xzf v1.0.4.tar.gz
cd morpheus-1.0.4

# 2. Compile (macOS)
cd src/
make clean
CFLAGS='-std=gnu89 -Wno-return-type' make LOADLIBES='-ll'

# 2. Compile (Linux)
cd src/
make clean
CFLAGS='-std=gnu89 -fcommon' make

# 3. Build stem libraries
cd ../stemlib/Greek/
PATH="$PATH:/path/to/bin" MORPHLIB='..' make
cd ../Latin/
PATH="$PATH:/path/to/bin" MORPHLIB='..' make

# 4. Copy to morpheus directory
mkdir -p /your/malaf/morpheus/bin
mkdir -p /your/malaf/morpheus/stemlib
cp src/anal/cruncher /your/malaf/morpheus/bin/
cp -r stemlib/Greek /your/malaf/morpheus/stemlib/
cp -r stemlib/Latin /your/malaf/morpheus/stemlib/
```

## Usage in Malaf

### Service Integration

Morpheus is integrated via `MorpheusService` in `core/services/morpheus_service.py`:

```python
from core.services.morpheus_service import morpheus_service

# Analyze Greek word
result = morpheus_service.analyze_greek_form('λόγος')

# Analyze Latin word
result = morpheus_service.analyze_latin_form('cactus')
```

### Admin Interface

Access Morpheus tokenization in the Django admin:
1. Go to PS (Passages) admin
2. Select a passage with Greek or Latin text
3. Click "Tokenize (Greek)" or "Tokenize (Latin)"
4. View morphological analysis and disambiguation options

### Batch Operations

Morpheus is used automatically in batch tagging operations for:
- Auto-annotation of Greek/Latin text
- Morphological analysis storage
- Lemma disambiguation

## Configuration by Environment

### Development (Local)

```python
# In your local environment or .env
MORPHEUS_PATH=/Users/yourname/malaf/morpheus
```

### Docker

```python
# Automatically set in Dockerfile
MORPHEUS_PATH=/app/morpheus
```

### Production

```python
# Option 1: Use included morpheus directory
MORPHEUS_PATH=/opt/malaf/morpheus

# Option 2: Install system-wide
MORPHEUS_PATH=/opt/morpheus
```

## Verification

### Check Installation

```bash
# Check if binary exists
ls -la morpheus/bin/cruncher

# Check if stemlibs exist
ls -la morpheus/stemlib/Greek/
ls -la morpheus/stemlib/Latin/

# Test Morpheus
export MORPHLIB=morpheus/stemlib
echo "λόγος" | morpheus/bin/cruncher -S -n
```

### In Docker

```bash
# Check Morpheus in running container
docker exec -it malaf-web-prod ls -la /app/morpheus/
docker exec -it malaf-web-prod /app/morpheus/bin/cruncher --version

# Test analysis
docker exec -it malaf-web-prod python manage.py shell
>>> from core.services.morpheus_service import morpheus_service
>>> morpheus_service.analyze_greek_form('λόγος')
```

### Django Admin

1. Navigate to `/admin/`
2. Open a PS record with Greek text
3. Click "Tokenize (Greek)"
4. Should see morphological analysis results

## Troubleshooting

### Binary Not Found

```bash
# Check path
echo $MORPHEUS_BIN
ls -la $MORPHEUS_BIN

# Ensure executable
chmod +x morpheus/bin/cruncher
```

### Stemlib Not Found

```bash
# Check library path
echo $MORPHEUS_LIB
ls -la $MORPHEUS_LIB

# Verify Greek and Latin directories exist
ls -la $MORPHEUS_LIB/Greek/
ls -la $MORPHEUS_LIB/Latin/
```

### Permission Denied

```bash
# Fix permissions
chmod -R 755 morpheus/
chmod +x morpheus/bin/cruncher
```

### Analysis Returns Empty

```bash
# Set MORPHLIB environment variable
export MORPHLIB=/path/to/morpheus/stemlib

# Or in Django settings
MORPHEUS_LIB=/path/to/morpheus/stemlib
```

## v0.4 Changes

### What's New
- ✅ **Consolidated directory structure** - Single clean `morpheus/` directory
- ✅ **Configurable paths** - All paths settable via environment variables
- ✅ **Docker-optimized** - Properly integrated into Docker images
- ✅ **No hardcoded paths** - Works across different environments

### What Was Removed
- ❌ `morpheus_src/` - Old source compilation directory
- ❌ `external/morpheus*` - Old download archives
- ❌ Duplicate files and directories

### Migration from Old Setup

If upgrading from a previous version:

```bash
# Old paths (no longer used)
/Users/nazim/malaf_0.4/morpheus_src/morpheus/src/anal/cruncher
/Users/nazim/malaf_0.4/morpheus/stemlib

# New path (consolidated)
morpheus/bin/cruncher
morpheus/stemlib
```

Update any custom scripts or configurations to use the new structure.

## Features

- ✅ **Greek morphological analysis** - Full Ancient Greek support
- ✅ **Latin morphological analysis** - Full Classical Latin support
- ✅ **Lemma disambiguation** - Handle ambiguous forms
- ✅ **All inflected forms** - Generate comprehensive paradigms
- ✅ **Integration with annotations** - Automatic morphological tagging
- ✅ **Batch processing** - Efficient bulk analysis
- ✅ **Docker support** - Seamless containerized deployment

## Further Reading

- [MORPHEUS_INTEGRATION.md](MORPHEUS_INTEGRATION.md) - Detailed integration documentation
- [Morpheus GitHub](https://github.com/perseids-tools/morpheus) - Official repository
- [Perseus Project](http://www.perseus.tufts.edu/) - Original Morpheus project

---

**Version:** 0.4  
**Last Updated:** October 24, 2025





