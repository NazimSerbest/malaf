# GitHub Upload Steps for v0.4 Release

## Pre-Upload Verification

### 1. Verify .gitignore is Working

```bash
cd /Users/nazim/malaf_0.4

# Check what will be committed
git status

# Should NOT see:
# - db.sqlite3
# - backups/ files
# - logs/ files
# - venv/
# - __pycache__/
# - *.pyc files

# If you see these files, they'll be ignored by .gitignore
```

### 2. Review Files to be Committed

```bash
# See what's changed
git diff

# See new files
git status --untracked-files
```

## Step-by-Step Upload Process

### Step 1: Commit All Changes

```bash
cd /Users/nazim/malaf_0.4

# Add all changes
git add -A

# Check what's staged
git status

# Commit with detailed message
git commit -m "Release v0.4: Pre-production ready with optimized Docker and Morpheus

Major Changes:
- Optimized Docker setup with multi-stage builds (~40% smaller images)
- Consolidated Morpheus into clean structure (74MB savings)
- Removed hardcoded paths, now fully configurable
- Enhanced documentation (5 new guides)
- Cleaned code: removed debug messages and deprecated files

Docker:
- Replaced Dockerfile with optimized version
- 4 docker-compose configurations for different use cases
- Production-ready docker-compose.prod.yml
- Complete deployment documentation

Morpheus:
- Consolidated from 3 directories (100MB) to 1 (26MB)
- Configurable paths via environment variables
- Docker-optimized integration
- Clean bin/stemlib structure

Documentation:
- DOCKER_DEPLOYMENT_GUIDE.md - Complete deployment guide
- DOCKER_FILES_EXPLAINED.md - Docker reference
- MORPHEUS_SETUP.md - Morpheus configuration
- CLEANUP_COMPLETED.md - Cleanup summary
- GITHUB_RELEASE_CHECKLIST.md - Release checklist

Code Quality:
- Removed debug print statements
- Moved deprecated files to legacy/ folder
- Updated README with detailed model documentation
- All functionality tested and working
"
```

### Step 2: Create Tag

```bash
# Create annotated tag
git tag -a v0.4 -m "Malaf v0.4 - Pre-Production Release

✨ Features:
- Rich data models with comprehensive metadata
- Standoff annotation system with Morpheus integration
- User permissions with language-based access control
- CSV import/export with templates and validation
- Batch operations with progress tracking and undo support
- Docker support with multiple deployment options
- Health monitoring and Prometheus metrics
- Redis caching with intelligent invalidation
- RESTful API with Swagger documentation

🐳 Docker Improvements:
- Multi-stage optimized Dockerfile (~40% image size reduction)
- Production-ready docker-compose.prod.yml
- Environment-based configuration with .env support
- Comprehensive deployment documentation
- 4 deployment options (simple, production, full, minimal)

🔧 Morpheus Integration:
- Consolidated clean structure (26MB, down from 100MB)
- Configurable paths (no hardcoding)
- Docker-optimized setup
- Full Greek and Latin morphological analysis
- Automatic disambiguation support

📚 Documentation:
- Enhanced README with detailed model schemas
- Complete Docker deployment guide
- Morpheus setup and configuration guide
- Docker files reference
- Release preparation checklist

🧹 Code Quality:
- Removed all debug messages
- Organized deprecated files in legacy/ folder
- Production-ready, clean codebase
- Comprehensive test coverage
- Security best practices

Database Models:
- PS (Passages) - 16 fields with hierarchical structure
- PS2 (Passage Details) - Large text field storage
- Tag - Hierarchical taxonomy with color coding
- QU (Questions) - Question-answer pairs
- UnifiedAnnotation - Standoff annotation with Morpheus
- 8 supporting models for operations and user management

Requirements:
- Python 3.11+
- Django 5.2.4
- Redis for caching
- PostgreSQL for production (SQLite for development)

License: MIT
"

# Verify tag
git tag -l -n9 v0.4
```

### Step 3: Push to GitHub

```bash
# Push main branch
git push origin main

# Push tags
git push origin v0.4

# Or push everything at once
git push origin main --tags
```

### Step 4: Create GitHub Release

1. Go to: https://github.com/NazimSerbest/malaf/releases

2. Click **"Draft a new release"**

3. Fill in the form:
   - **Choose a tag:** Select `v0.4` (will be created on publish if pushed)
   - **Release title:** `Malaf v0.4 - Pre-Production Release`
   - **Description:** Copy from below ⬇️

4. Copy this release description:

```markdown
# Malaf v0.4 - Pre-Production Release 🚀

A non-commercial, research-focused Django application for managing classical texts with advanced morphological analysis, standoff annotation, and comprehensive data management tools.

**🎓 Research & Educational Use Only** - Malaf adheres to fair code and open data principles, integrating components with non-commercial licenses (CC BY-NC 4.0, GPL-3.0). See [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) for full licensing details.

## ✨ What's New in v0.4

### 🐳 Docker Optimization
- **Multi-stage Dockerfile** - 40% smaller images (~500-600MB vs 800-900MB)
- **Production-ready compose** - `docker-compose.prod.yml` with PostgreSQL, Nginx, Celery
- **4 deployment options** - Simple (dev), Production, Full (monitoring), Minimal
- **Environment configuration** - Complete .env support with .env.example
- **Comprehensive documentation** - Step-by-step deployment guides

### 🔧 Morpheus Integration Overhaul
- **Consolidated structure** - Single clean directory (26MB, down from 100MB)
- **Configurable paths** - No hardcoded paths, environment variable support
- **Docker-optimized** - Seamless container integration
- **Tested functionality** - Greek and Latin tokenization verified

### 📚 Enhanced Documentation
- **DOCKER_DEPLOYMENT_GUIDE.md** - Complete production deployment guide
- **DOCKER_FILES_EXPLAINED.md** - Reference for all Docker configurations
- **MORPHEUS_SETUP.md** - Morpheus installation and configuration
- **CLEANUP_COMPLETED.md** - Technical details of v0.4 improvements
- **Enhanced README** - Detailed model schemas and feature descriptions

### 🧹 Code Quality
- Removed all debug print statements
- Organized deprecated files in `legacy/` folder
- Updated model documentation
- Production-ready clean codebase
- No breaking changes - full backward compatibility

## 🚀 Quick Start

### Docker (Recommended)

**Simple Setup (Development):**
```bash
git clone https://github.com/NazimSerbest/malaf.git
cd malaf
docker-compose -f docker-compose-simple.yml up --build
# Access: http://localhost:8080/admin/
```

**Production Setup:**
```bash
git clone https://github.com/NazimSerbest/malaf.git
cd malaf
cp .env.example .env
# Edit .env with your settings
docker-compose -f docker-compose.prod.yml up --build -d
docker exec -it malaf-web-prod python manage.py createsuperuser
# Access: http://localhost/admin/
```

### Local Development

```bash
git clone https://github.com/NazimSerbest/malaf.git
cd malaf
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
# Access: http://127.0.0.1:8000/admin/
```

## 📊 Core Features

- **Rich Data Models** - PS, PS2, Tag, QU, UnifiedAnnotation with 8 supporting models
- **Standoff Annotation** - Modern character-offset annotation system
- **Morpheus Integration** - Ancient Greek and Latin morphological analysis
- **User Permissions** - Language-based access control for annotators
- **CSV Import/Export** - Templates, validation, duplicate handling
- **Batch Operations** - Automated tagging with progress tracking and undo
- **Docker Ready** - Multiple deployment configurations
- **Health Monitoring** - Built-in checks and Prometheus metrics
- **RESTful API** - Swagger documentation
- **Redis Caching** - High-performance intelligent caching

## 🎓 Project Philosophy

Malaf is committed to:
- **Fair Code Principles** - Open, transparent development with clear licensing
- **Open Data** - Accessibility of research tools and linguistic data
- **Academic Integrity** - Proper attribution of all sources
- **Non-Commercial Research** - Supporting scholarly community

**Permitted Uses:** Academic research, education, non-commercial scholarly work  
**Restricted Uses:** Commercial applications (see licensing section below)

## 📋 Database Models

### Core Models
- **PS (Passages)** - 16 fields with hierarchical structure and date parsing
- **PS2 (Passage Details)** - Editions, commentaries, translations
- **Tag** - Hierarchical taxonomy with color coding and URLs
- **QU (Questions)** - Question-answer pairs
- **UnifiedAnnotation** - Standoff annotations with Morpheus integration

### Supporting Models (12 total)
- Import/Export management (ImportTemplate, ImportSession, ImportLog)
- Operation logging (ImportExportLog, BatchTagLog, BatchTagCommandLog)
- User management (UserProfile, UserFavorite)
- Undo support (BatchTagUndoLog)

## 🔧 Requirements

- **Python:** 3.11+
- **Django:** 5.2.4
- **Redis:** For caching and sessions
- **PostgreSQL:** Recommended for production (SQLite for development)
- **Docker:** 20.10+ (optional)

## 📚 Documentation

- [README.md](README.md) - Main documentation
- [DOCKER_DEPLOYMENT_GUIDE.md](DOCKER_DEPLOYMENT_GUIDE.md) - Complete deployment guide
- [DOCKER_FILES_EXPLAINED.md](DOCKER_FILES_EXPLAINED.md) - Docker reference
- [MORPHEUS_SETUP.md](MORPHEUS_SETUP.md) - Morpheus configuration
- [MORPHEUS_INTEGRATION.md](MORPHEUS_INTEGRATION.md) - Morpheus integration details
- [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) - General deployment guide

## 🔄 Upgrading from Previous Versions

This release maintains full backward compatibility. No breaking changes.

**Key changes:**
- Morpheus paths now configurable (old hardcoded paths still work as fallback)
- Docker files consolidated (old ones moved to `legacy/` folder)
- New environment variables available (optional, with sensible defaults)

## 🐛 Known Issues

None at release time. Report issues at: https://github.com/NazimSerbest/malaf/issues

## 🙏 Credits & Acknowledgments

Malaf integrates several open-source projects and data sources:

- **Morpheus** - Morphological analysis engine ([MPL-2.0](https://github.com/perseids-tools/morpheus))
- **pycollatinus** - Latin morphological analyzer ([GPL-3.0](https://github.com/PonteIneptique/collatinus-python))
- **LemmatizedAncientGreekXML** - Greek corpus by Giuseppe Celano ([CC BY-NC 4.0](https://github.com/gcelano/LemmatizedAncientGreekXML))
- Built with Django, PostgreSQL, Redis, Docker

**📖 Citation:** If you use Malaf in academic work, please cite Malaf and the relevant integrated components. See [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) for citation guidelines.

## 📄 License

**Malaf Core:** MIT License  
**Effective License:** Non-commercial research use (due to GPL-3.0 and CC BY-NC 4.0 components)

**Full Details:** [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) - Complete licensing information, citations, and fair code compliance

---

**Release Date:** October 24, 2025  
**Version:** 0.4  
**Python:** 3.11+  
**Django:** 5.2.4
```

5. **Optional:** Check "Set as the latest release"

6. Click **"Publish release"**

## Post-Release Verification

```bash
# Verify release is live
open https://github.com/NazimSerbest/malaf/releases/tag/v0.4

# Clone fresh copy to test
cd /tmp
git clone https://github.com/NazimSerbest/malaf.git
cd malaf
git checkout v0.4

# Test Docker build
docker build -t malaf:v0.4-test .

# Test simple deployment
docker-compose -f docker-compose-simple.yml up -d
curl http://localhost:8080/health/

# Cleanup test
docker-compose -f docker-compose-simple.yml down
cd ..
rm -rf malaf
```

## Troubleshooting

### Issue: Push rejected (need to pull first)

```bash
git pull origin main --rebase
git push origin main --tags
```

### Issue: Tag already exists

```bash
# Delete local tag
git tag -d v0.4

# Delete remote tag (if pushed)
git push origin :refs/tags/v0.4

# Recreate tag
git tag -a v0.4 -m "..."
git push origin v0.4
```

### Issue: Large files causing push to fail

```bash
# Check repository size
du -sh .git

# Verify .gitignore is working
git status --ignored

# If database/logs are showing up, add to .gitignore:
echo "db.sqlite3" >> .gitignore
echo "backups/" >> .gitignore
echo "logs/" >> .gitignore
git rm --cached db.sqlite3
git rm -r --cached backups/
git rm -r --cached logs/
git commit -m "Remove database and logs from git"
```

## Success Checklist

- [ ] All changes committed
- [ ] Tag v0.4 created
- [ ] Pushed to GitHub
- [ ] Release created on GitHub
- [ ] Release is marked as latest
- [ ] Fresh clone works
- [ ] Docker build works
- [ ] Documentation is accurate

---

**Ready to push!** Follow the steps above to complete the release. 🚀

