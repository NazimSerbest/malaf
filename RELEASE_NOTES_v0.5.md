# Malaf v0.5 - Production Release

## Release Summary

Malaf v0.5 is a production-ready release with enhanced security, Docker optimization, and user activity logging.

### Key Features:
- ✅ **Security Hardening**: Environment-based configuration for all sensitive settings
- ✅ **Docker Production Ready**: Multi-stage builds with optimized images
- ✅ **User Activity Logging**: Complete audit trail for user actions
- ✅ **Enhanced Permissions**: Granular user access controls
- ✅ **Migration Stability**: Resolved all database migration conflicts
- ✅ **SQLite Compatible**: Optimized for production SQLite deployments

### Code Quality Improvements

✅ **Removed Debug Messages**
- Cleaned up debug print statements from:
  - `core/admin/ps/admin.py` - CSRF token debug logs
  - `core/admin/views/disambiguator_views.py` - Disambiguator debug logs (3 occurrences)
  - `core/services/frontend_annotation_service.py` - Annotation service debug logs
  - `core/utils/cache_utils.py` - Cache invalidation debug messages

✅ **Organized Development Files**
- Created `legacy/` folder for deprecated scripts and documentation
- Moved 18 development-only files to legacy folder:
  - 8 one-time migration/update scripts
  - 6 optimization and tracking summary documents
  - 4 miscellaneous development artifacts
- Added `legacy/README_LEGACY.md` for documentation

✅ **Updated Documentation**
- Enhanced README.md with detailed model descriptions:
  - Expanded PS model documentation with all fields
  - Detailed UnifiedAnnotation system documentation
  - Added supporting models section (ImportTemplate, ImportSession, UserProfile, etc.)
  - Updated features list to reflect current capabilities
- Kept relevant documentation:
  - README.md - Main project documentation
  - DEPLOYMENT_GUIDE.md - Deployment instructions
  - MORPHEUS_INTEGRATION.md - Morpheus feature documentation
  - greek_forms_project/README_UNIQUE_TOKENS.md - Greek forms documentation

✅ **Cleaned Build Artifacts**
- Removed all `.pyc` files
- Removed all `__pycache__` directories

### Files Retained in Root

**Essential Utilities:**
- `create_superuser.py` - Superuser creation utility for initial setup
- `monitor_batch.py` - Batch operation monitoring utility

**Deployment Scripts:**
- `backup_database.sh` / `backup_database_improved.sh` - Database backup utilities
- `check_backup_status.sh` - Backup verification
- `setup_cron_backup.sh` - Automated backup setup
- `database_health_check.sh` - Health monitoring
- `setup_morpheus.sh` - Morpheus installation
- `safe_migration.sh` - Safe database migrations
- `start_server.sh` - Server startup
- `quick_start.sh` - Quick start utility

**Docker Configuration:**
- `Dockerfile` - Container definition
- `docker-compose.yml` - Full production setup
- `docker-compose-simple.yml` - SQLite + Redis setup
- `docker-compose-minimal.yml` - Minimal Django setup
- `docker-entrypoint.sh` - Container entry point

**Configuration Files:**
- `nginx.conf` - Nginx configuration
- `redis.conf` - Redis configuration
- `prometheus.yml` - Metrics configuration
- `sqlite_optimization.sql` - Database optimization
- `requirements.txt` - Python dependencies
- `Makefile` - Build automation

### Current Database Models

**Core Models:**
- PS (Passages) - 16 fields with auto-generated names, hierarchical structure
- PS2 (Passage Details) - Separate storage for large text fields
- Tag - Hierarchical taxonomy with color coding
- QU (Questions) - Question-answer pairs

**Annotation System:**
- UnifiedAnnotation - Standoff annotation with morphological analysis

**Supporting Models:**
- ImportTemplate, ImportSession, ImportLog - Import management
- ImportExportLog, BatchTagLog, BatchTagCommandLog, BatchTagUndoLog - Operation tracking
- UserProfile - Language-based permissions
- UserFavorite - User-specific favorites

### Codebase Structure

```
malaf_0.4/
├── core/                    # Django app
│   ├── admin/              # Modular admin interface (37 files)
│   ├── api/                # REST API endpoints
│   ├── management/         # Django commands (59 files)
│   ├── services/           # Business logic (29 files)
│   ├── templates/          # HTML templates (50 files)
│   ├── static/             # CSS/JS/images (41 files)
│   └── models.py           # Database models (1493 lines)
├── malaf/                  # Django project settings
├── legacy/                 # Development artifacts (archived)
├── greek_forms_project/    # Greek forms database
├── morpheus/               # Morpheus integration
├── external/               # External dependencies
├── static/                 # Static files
├── staticfiles/            # Collected static files
├── backups/                # Database backups
├── logs/                   # Application logs
└── venv/                   # Virtual environment

Key Files:
- README.md                 # Main documentation
- DEPLOYMENT_GUIDE.md       # Deployment instructions
- MORPHEUS_INTEGRATION.md   # Feature documentation
- requirements.txt          # Dependencies (40 packages)
```

### Key Features

- **Rich Data Models** with comprehensive metadata
- **Standoff Annotation System** with Morpheus integration
- **User Permissions** with language-based access control
- **CSV Import/Export** with templates and validation
- **Batch Operations** with progress tracking and undo
- **Docker Support** with multiple deployment options
- **Health Monitoring** and metrics collection
- **Redis Caching** with intelligent invalidation
- **RESTful API** with Swagger documentation

### Next Steps

The codebase is now clean and ready for:
1. Creating a GitHub release
2. Docker image building and optimization
3. Production deployment

---

**Release Date**: November 19, 2025
**Python Version**: 3.11+
**Django Version**: 5.2.4
**Database**: SQLite (production-ready)
**License**: MIT





