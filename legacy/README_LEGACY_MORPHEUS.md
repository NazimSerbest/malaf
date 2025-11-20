# Legacy Morpheus Directories

These directories contain old Morpheus installations that have been consolidated.

## Directories

- `morpheus_old/` - Original mixed morpheus directory
- `morpheus_src_old/` - Source compilation directory
- `external_old/` - Download archives and source

## Why Consolidated?

The old setup had Morpheus files scattered across three directories (~100MB total):
- Binary in `morpheus_src/`
- Stemlib in `morpheus/`
- Source archives in `external/`
- Hardcoded paths mixing multiple locations

## New Structure (v0.4)

All consolidated into single clean directory:
```
morpheus/
├── bin/cruncher
└── stemlib/
    ├── Greek/
    └── Latin/
```

**Benefits:**
- ✅ Single location (26MB instead of 100MB)
- ✅ No duplicate files
- ✅ Configurable paths (no hardcoding)
- ✅ Docker-optimized
- ✅ Works across environments

These legacy directories are kept for reference but are not used by the application.
