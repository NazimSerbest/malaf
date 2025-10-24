# GitHub Release Checklist for Malaf v0.4

This checklist ensures a clean and professional release to GitHub.

## Pre-Release Verification

### ✅ Code Quality
- [x] Removed all debug print statements
- [x] Moved deprecated files to `legacy/` folder
- [x] Cleaned up `__pycache__` and `.pyc` files
- [x] No TODO/FIXME comments in production code
- [x] Code follows PEP 8 style guidelines

### ✅ Documentation
- [x] Updated README.md with current features
- [x] Added detailed model documentation
- [x] Created DOCKER_DEPLOYMENT_GUIDE.md
- [x] Created RELEASE_NOTES_v0.4.md
- [x] All documentation reflects current functionality

### ✅ Docker Configuration
- [x] Created optimized Dockerfile (multi-stage build)
- [x] Created production docker-compose.prod.yml
- [x] Added .dockerignore file
- [x] Created .env.example for configuration
- [x] Tested all docker-compose configurations

### ✅ Git Configuration
- [x] Updated .gitignore to exclude:
  - Database files (db.sqlite3, *.db)
  - Backups folder and all backup files
  - Log files and logs folder
  - Environment files (.env, .env.*)
  - Build artifacts (__pycache__, *.pyc)

## Files to EXCLUDE from GitHub

These files/folders should NOT be pushed to GitHub (handled by .gitignore):

```
❌ db.sqlite3              # Database file
❌ backups/                # All backup files
❌ logs/                   # Log files
❌ media/                  # User uploads (if any)
❌ staticfiles/            # Collected static files
❌ venv/                   # Virtual environment
❌ .env                    # Environment variables
❌ __pycache__/            # Python cache
❌ *.pyc                   # Compiled Python files
❌ ssl/                    # SSL certificates
```

## Files to INCLUDE in GitHub

Essential files for the release:

```
✅ Core Application
   - core/                 # Django app
   - malaf/                # Project settings
   - manage.py

✅ Documentation
   - README.md
   - DEPLOYMENT_GUIDE.md
   - DOCKER_DEPLOYMENT_GUIDE.md
   - MORPHEUS_INTEGRATION.md
   - RELEASE_NOTES_v0.4.md
   - GITHUB_RELEASE_CHECKLIST.md (this file)

✅ Docker Configuration
   - Dockerfile
   - Dockerfile.optimized
   - docker-compose.yml
   - docker-compose-simple.yml
   - docker-compose-minimal.yml
   - docker-compose.prod.yml
   - docker-entrypoint.sh
   - .dockerignore
   - .env.example

✅ Configuration Files
   - requirements.txt
   - nginx.conf
   - redis.conf
   - prometheus.yml
   - Makefile

✅ Utilities
   - create_superuser.py
   - monitor_batch.py
   - *.sh scripts (deployment helpers)

✅ Dependencies
   - external/             # External dependencies
   - morpheus/             # Morpheus integration
   - morpheus_src/         # Morpheus source
   - greek_forms_project/  # Greek forms database

✅ Static Assets
   - static/               # Static files (templates for collectstatic)

✅ Version Control
   - .gitignore
   - .gitattributes (if exists)

✅ Development
   - legacy/               # Archived development files
```

## Release Steps

### 1. Final Verification

```bash
# Verify .gitignore is working
cd /Users/nazim/malaf_0.4
git status

# Should NOT show:
# - db.sqlite3
# - backups/
# - logs/
# - venv/
# - __pycache__/

# Verify Docker builds
docker build -f Dockerfile.optimized -t malaf:test .
docker-compose -f docker-compose.prod.yml config
```

### 2. Clean Working Directory

```bash
# Remove untracked files (be careful!)
git clean -fdx --dry-run  # Preview what will be removed
git clean -fdx            # Actually remove (if safe)

# Or manually remove:
rm -rf __pycache__
find . -name "*.pyc" -delete
find . -type d -name "__pycache__" -delete
```

### 3. Commit All Changes

```bash
cd /Users/nazim/malaf_0.4

# Add all tracked files
git add -A

# Verify what will be committed
git status

# Commit with meaningful message
git commit -m "Release v0.4: Production-ready with optimized Docker setup

- Removed debug messages and cleaned code
- Moved deprecated files to legacy/ folder
- Updated README with comprehensive model documentation
- Added optimized multi-stage Dockerfile
- Created production docker-compose configuration
- Enhanced deployment documentation
- Updated .gitignore to exclude db and backups
"
```

### 4. Tag the Release

```bash
# Create annotated tag
git tag -a v0.4 -m "Malaf v0.4 - Pre-Production Release

Features:
- Rich data models with comprehensive metadata
- Standoff annotation system with Morpheus integration
- User permissions with language-based access control
- CSV import/export with templates
- Batch operations with progress tracking
- Docker support with multiple deployment options
- Health monitoring and metrics
- Redis caching with intelligent invalidation
- RESTful API with Swagger documentation

Docker Improvements:
- Multi-stage optimized Dockerfile (~40% size reduction)
- Production-ready docker-compose configuration
- Comprehensive deployment documentation
- Environment-based configuration

Documentation:
- Updated README with detailed model descriptions
- Docker deployment guide
- Release notes and checklists
- Security best practices
"

# Verify tag
git tag -n9 v0.4
```

### 5. Push to GitHub

```bash
# Push main branch
git push origin main

# Push tags
git push origin v0.4

# Or push everything
git push origin main --tags
```

### 6. Create GitHub Release

1. Go to https://github.com/NazimSerbest/malaf/releases
2. Click "Draft a new release"
3. Select tag: `v0.4`
4. Release title: `Malaf v0.4 - Pre-Production Release`
5. Description: Copy from `RELEASE_NOTES_v0.4.md`
6. Attach files (optional):
   - None needed - all code is in the repository
7. Check "Set as the latest release"
8. Click "Publish release"

## Post-Release Verification

### Test the Release

```bash
# Clone fresh copy
cd /tmp
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# Verify no database/logs in repository
ls -la | grep -E "db.sqlite3|backups|logs"
# Should return nothing

# Test Docker build
docker build -f Dockerfile.optimized -t malaf:v0.4 .

# Test simple deployment
cp .env.example .env
# Edit .env with test values
docker-compose -f docker-compose-simple.yml up -d

# Access and verify
curl http://localhost:8080/health/

# Cleanup
docker-compose -f docker-compose-simple.yml down
cd ..
rm -rf malaf
```

### Share the Release

- [ ] Update project website (if applicable)
- [ ] Announce on social media
- [ ] Update Docker Hub (if publishing images)
- [ ] Notify users/contributors

## Docker Hub Release (Optional)

If publishing to Docker Hub:

```bash
# Login to Docker Hub
docker login

# Build and tag
docker build -f Dockerfile.optimized -t nazimserbest/malaf:0.4 .
docker tag nazimserbest/malaf:0.4 nazimserbest/malaf:latest

# Push to Docker Hub
docker push nazimserbest/malaf:0.4
docker push nazimserbest/malaf:latest
```

## Rollback Plan

If issues are discovered after release:

```bash
# Revert to previous version
git revert <commit-hash>
git push origin main

# Delete problematic tag (locally and remotely)
git tag -d v0.4
git push origin :refs/tags/v0.4

# Create fixed version
# ... make fixes ...
git tag -a v0.4.1 -m "Hotfix for v0.4"
git push origin main --tags
```

## Security Checklist

Before releasing, verify:

- [ ] No hardcoded passwords or secrets
- [ ] No API keys or tokens in code
- [ ] .env.example has placeholder values only
- [ ] SSL/TLS configuration documented
- [ ] Security best practices documented
- [ ] Dependencies are up-to-date
- [ ] No known security vulnerabilities

## Support Plan

After release:

- [ ] Monitor GitHub issues
- [ ] Respond to questions within 48 hours
- [ ] Track bug reports
- [ ] Plan next release features
- [ ] Update documentation as needed

---

**Release Manager**: Nazim Serbest  
**Release Date**: October 24, 2025  
**Version**: 0.4 (Pre-Production)  
**Status**: Ready for Release ✅

