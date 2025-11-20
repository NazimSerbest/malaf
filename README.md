# Malaf

A clean, optimized Django application for managing textual data with advanced morphological analysis, standoff annotation, and comprehensive data management tools for classical languages research.

[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![Django](https://img.shields.io/badge/Django-5.2.4-green.svg)](https://www.djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT%20%2B%20Components-blue.svg)](ACKNOWLEDGMENTS.md)
[![Research](https://img.shields.io/badge/Use-Research%20Only-green.svg)](https://github.com/NazimSerbest/malaf)

## 🎓 Research & Non-Commercial Project

**Malaf is a non-commercial, research-focused application** designed for academic study of classical texts. The project adheres to **fair code** and **open data principles** as it approaches production readiness.

**Intended Use:**
- ✅ Academic research and education
- ✅ Non-commercial scholarly work
- ✅ Open source development and collaboration
- ❌ Commercial applications (restricted by component licenses)

**License Compliance:** This project integrates components with non-commercial restrictions (CC BY-NC 4.0 for Greek data, GPL-3.0 for Latin tools). See [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) for full details.

## ✨ Features

- **Rich Data Models**: PS (textual data), PS2 (contextual data), Tag (hierarchical taxonomy), QU (research questions/answers), UnifiedAnnotation (standoff annotations)
- **CSV Import/Export**: Full data import/export with column-based options and templates
- **Interactive Import**: Review and handle duplicates with side-by-side comparison
- **Advanced Admin Interface**: Customizable views with toggle functionality, natural sorting, and advanced filtering
- **Standoff Annotation System**: Modern character-offset-based annotation for linguistic analysis
- **Morphological Integration**: Morpheus engine integration for Ancient Greek and Latin
- **User Permissions**: Granular language-based access control for annotators and disambiguators
- **Batch Tagging**: Automated and semi-automatic tagging with progress tracking
- **Operation Logging**: Comprehensive audit trail for all data operations with undo support
- **Docker Ready**: Full containerization with multiple deployment options (simple, full, minimal)
- **Health Monitoring**: Built-in health checks and metrics with Prometheus integration
- **API Support**: RESTful API with Swagger documentation and filtering
- **Redis Caching**: High-performance caching with intelligent invalidation
- **Background Tasks**: Celery integration for async processing

## Database Schema

### PS (Passages)
The primary model for storing textual passages with bibliographic metadata:
- **name**: Auto-generated identifier (format: `Author|Title|Level1.Level2.Level3`)
- **author**: Author name
- **title**: Work title
- **passage_level1, passage_level2, passage_level3**: Hierarchical passage labels (e.g., Book, Chapter, Section)
- **passage_level1_number, passage_level2_number, passage_level3_number**: Numeric identifiers for each level
- **content_text**: Main text content
- **source**: Source information
- **lang**: Language code
- **date**: Date expression (supports ranges, circa, BC/AD notation)
- **century_earliest, century_latest**: Parsed date boundaries
- **century_earliest_num**: Numeric date for efficient sorting/filtering
- **form**: Work form (Verse/Prose)

### PS2 (Passage Details)
Stores large text fields separately for performance:
- **name**: Corresponds to PS record name
- **editions**: Edition information
- **commentaries**: Commentary text
- **translations**: Translation text

### Tag (Phenomenon Classification)
Hierarchical taxonomy for annotating linguistic phenomena:
- **name**: Tag name (primary identifier)
- **fileable_under**: Parent category for hierarchical organization
- **rgb**: Color code for visual display (hex format)
- **url**: Optional reference URL

### QU (Questions/Queries)
Question-answer pairs for structured annotations:
- **name**: Question identifier
- **answer**: Answer content with embedded references

### UnifiedAnnotation (Standoff Annotation System)
Modern annotation system supporting linguistic analysis:
- **Source/Target**: Generic foreign keys supporting PS, QU, or Tag records
  - **source_type, source_id, source_name**: What is being annotated
  - **target_type, target_id, target_name**: What it points to (Tag, PS, QU, or relationships)
- **Offsets**: Character-based positioning (`start_offset`, `end_offset`, `snippet`)
- **Annotation Type**: Manual, Semi-Auto, or Auto
- **Morphological Analysis**: Integration with Morpheus for Greek/Latin
  - **ambi_lemma**: Ambiguous lemma options (pipe-separated)
  - **disambiguated_lemma**: Resolved lemma
  - **morphological_analysis**: Detailed morphological information
  - **disambiguated_morphology, ambi_dependency, disambiguated_dependency**: Advanced linguistic features
- **Metadata**: User attribution, timestamps, confidence scores, language tags

### Supporting Models

**Import/Export Management:**
- **ImportTemplate**: Reusable import configurations with field mappings and validation rules
- **ImportSession**: Tracks import operations with progress, statistics, and error details
- **ImportLog**: Detailed row-level import logs

**Operation Logging:**
- **ImportExportLog**: Audit trail for all import/export operations
- **BatchTagLog**: Detailed logs for batch tagging operations
- **BatchTagCommandLog**: Command history for batch operations with re-execution support
- **BatchTagUndoLog**: Undo information for reversible batch operations

**User Management:**
- **UserProfile**: Language-based permissions for annotator and disambiguator access
- **UserFavorite**: User-specific favorites for texts (author-title pairs) and tags

## 🚀 Quick Start

### Option 1: Docker (Recommended)

**📘 For detailed Docker deployment instructions, see [DOCKER_DEPLOYMENT_GUIDE.md](DOCKER_DEPLOYMENT_GUIDE.md)**

#### 🐳 Simple Docker Setup (SQLite + Redis)
```bash
# Clone the repository
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# Build and run with SQLite (no external dependencies)
docker-compose -f docker-compose-simple.yml up --build

# Access the application
# URL: http://localhost:8080/admin/
# Health Check: http://localhost:8080/health/
```

#### 🐳 Production Docker Setup (PostgreSQL + Optimized)
```bash
# Copy and configure environment
cp .env.example .env
# Edit .env with your settings

# Build and run with optimized configuration
docker-compose -f docker-compose.prod.yml up --build -d

# Create superuser
docker exec -it malaf-web-prod python manage.py createsuperuser

# Access the application
# URL: http://localhost/admin/
# Health Check: http://localhost/health/
```

#### 🐳 Minimal Docker Setup (Django only)
```bash
# Basic Django setup
docker-compose -f docker-compose-minimal.yml up --build

# Access the application
# URL: http://localhost:8000/admin/
```

### Option 2: Local Development

#### Prerequisites
- Python 3.11+
- Redis (for caching and sessions)
- Virtual environment

#### 1. Setup Environment
```bash
# Clone the repository
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

#### 2. Database Setup
```bash
# Run migrations
python manage.py migrate

# Create superuser
python create_superuser.py
# OR use Django's built-in command:
# python manage.py createsuperuser
```

#### 3. Start Redis (Required)
```bash
# On macOS with Homebrew
brew install redis
brew services start redis

# On Ubuntu/Debian
sudo apt-get install redis-server
sudo systemctl start redis

# On Windows (using Docker)
docker run -d -p 6379:6379 redis:alpine
```

#### 4. Run Development Server
```bash
python manage.py runserver 127.0.0.1:8006
```

#### 5. Access Admin Interface
- **URL**: http://127.0.0.1:8006/admin/
- **Health Check**: http://127.0.0.1:8006/health/
- **Default credentials**: admin / (password set during creation)

## ⚙️ Configuration

### Environment Variables

The application supports comprehensive environment-based configuration:

```bash
# Security settings
export SECRET_KEY="your-secret-key-here"
export DEBUG="False"
export ALLOWED_HOSTS="yourdomain.com,localhost"

# Database (optional - defaults to SQLite)
export DATABASE_URL="postgresql://user:pass@host:5432/db"
export REDIS_URL="redis://host:6379/1"

# Admin password
export MALAF_ADMIN_PASSWORD="your-admin-password"
```

### 🐳 Docker Configuration

#### Environment Variables for Docker
```bash
# Database
DATABASE_URL=postgresql://malaf:malaf_password@postgres:5432/malaf
REDIS_URL=redis://redis:6379/1

# Django settings
SECRET_KEY=your-secret-key-here
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0

# Celery
CELERY_BROKER_URL=redis://redis:6379/3
CELERY_RESULT_BACKEND=redis://redis:6379/4
```

#### Docker Compose Options

| Setup | File | Description | Use Case |
|-------|------|-------------|----------|
| **Simple** | `docker-compose-simple.yml` | SQLite + Redis | Development, testing |
| **Production** | `docker-compose.prod.yml` | PostgreSQL + Redis + Nginx (Optimized) | Production deployment |
| **Full Stack** | `docker-compose.yml` | PostgreSQL + Redis + Monitoring | Full feature testing |

📘 **Documentation:**
- [DOCKER_DEPLOYMENT_GUIDE.md](DOCKER_DEPLOYMENT_GUIDE.md) - Complete deployment guide
- [DOCKER_FILES_EXPLAINED.md](DOCKER_FILES_EXPLAINED.md) - Docker files reference
- [MORPHEUS_SETUP.md](MORPHEUS_SETUP.md) - Morpheus configuration guide

## 📊 Data Management

### 📥 Interactive Import
The enhanced interactive import system is the primary method for importing CSV data:

1. **Access**: Admin → Tools → Interactive Import
2. **Select Model**: Choose PS, Tag, or QU
3. **Upload CSV**: Select your data file
4. **Review**: Configure duplicate handling options
5. **Execute**: Import with your configured settings

### 📤 Enhanced Export
The unified export system provides comprehensive data export capabilities:

1. **Access**: Admin → Tools → Export
2. **Select Tables**: Choose which tables to export
3. **Choose Columns**: Select specific columns for each table
4. **Configure Filters**: Set filtering options
5. **Download**: Get ZIP file with separate CSV files

### 🔄 Batch Operations
- **Advanced Batch Tagging**: 
  - **Auto Tagging**: Fully automated batch tagging with pattern matching
  - **Semi-Auto Tagging**: User-guided batch operations with preview
  - **Multi-Batch Operations**: Execute multiple batch actions in sequence
  - **Progress Tracking**: Real-time progress monitoring with cancellation support
  - **Comprehensive Logging**: Full audit trail with undo capabilities
- **Enhanced Import/Export**:
  - **Interactive Import**: Preview, validate, and configure imports
  - **Duplicate Detection**: Smart duplicate handling with side-by-side comparison
  - **Data Validation**: Comprehensive validation with error reporting
  - **Async Processing**: Background processing for large datasets
  - **Export Filtering**: Advanced filtering and column selection
- **Operation Management**:
  - **Undo Support**: Rollback batch operations
  - **History Tracking**: Complete operation history and statistics
  - **Lock Management**: Prevent concurrent operations

## 🎛️ Admin Interface Features

### 📝 PS Table
- **Toggle Columns**: Editions, Translations, and Commentaries have toggle functionality
- **Natural Sorting**: Automatic sorting by name with numeric handling
- **Search and Filter**: Full-text search capabilities
- **Bulk Operations**: Mass edit and update capabilities

### 🏷️ Tag Table
- **Hyperlink URLs**: Clickable links in URL fields
- **Multiple Filters**: Filter by FileableUnder and RGB categories
- **Search**: Search across ObjectID and Name fields
- **Color Coding**: Visual RGB color display

### ❓ QU Table
- **Answer Preview**: Long answers truncated with preview functionality
- **Search**: Full-text search across questions and answers
- **Bulk Edit**: Mass update capabilities

## 📁 Project Structure

```
malaf/
├── core/                           # Django app (models, admin, views)
│   ├── admin/                      # Custom admin interface
│   ├── api/                        # REST API endpoints
│   ├── services/                   # Business logic services
│   └── views_package/              # Health monitoring views
├── malaf/                          # Django project settings
│   ├── settings.py                 # Main settings
│   ├── settings_docker.py         # Docker-specific settings
│   ├── urls.py                     # Main URL configuration
│   └── urls_docker.py              # Docker URL configuration
├── static/                         # Static files
├── templates/                      # Django templates
├── docker-compose*.yml            # Docker configurations
├── Dockerfile                      # Docker image definition
├── requirements.txt                # Python dependencies
└── manage.py                       # Django management script
```

## 📦 Dependencies

### Core Framework
- **Django 5.2.4** - Web framework
- **Python 3.11+** - Runtime environment

### Key Packages
- **django-filter 25.1** - Advanced filtering
- **django-htmx 1.23.2** - HTMX integration
- **djangorestframework 3.14.0** - REST API
- **django-redis 5.4.0** - Redis caching
- **celery 5.3.4** - Async task processing

### Monitoring & Performance
- **django-prometheus 2.3.1** - Metrics collection
- **django-health-check 3.20.0** - Health monitoring
- **psutil 5.9.6** - System monitoring
- **gunicorn 21.2.0** - Production WSGI server

## ⚡ Performance Features

- **🚀 Redis Caching**: Intelligent caching with automatic invalidation
- **🔄 Async Processing**: Celery workers for background tasks
- **💾 Database Optimization**: Connection pooling and query optimization
- **📊 Monitoring**: Health checks, metrics, and alerting
- **🎯 API Performance**: RESTful API with rate limiting
- **📈 Metrics Collection**: Prometheus integration for monitoring

## 💾 Backup and Recovery

### Automated Backups
```bash
# Setup automatic daily backup
./setup_cron_backup.sh

# Manual backup
./backup_database.sh

# Restore from backup
python manage.py restore_backup backup_filename.sqlite3.gz
```

### Docker Backup
```bash
# Backup database in Docker
docker-compose exec web python manage.py dumpdata > backup.json

# Restore database in Docker
docker-compose exec web python manage.py loaddata backup.json
```

## 🏗️ Architecture

The application uses a modern, modular architecture:

- **🔧 Service Layer**: Business logic separated into dedicated services
- **📱 Modular Views**: Admin views organized by functionality
- **📝 Standoff Annotations**: Modern annotation system for text relationships
- **🗄️ Clean Models**: Optimized database models with proper constraints
- **🐳 Container Ready**: Full Docker support with multiple deployment options
- **📊 Monitoring**: Built-in health checks and metrics collection

## 🔄 API Endpoints

### Health & Monitoring
- `GET /health/` - Basic health check
- `GET /health/detailed/` - Detailed system metrics
- `GET /health/metrics/` - System performance metrics

### Admin & Data
- `GET /admin/` - Django admin interface
- `GET /api/` - REST API endpoints
- `GET /api/docs/` - Swagger API documentation

## 🆕 What's New

### ✨ Major Improvements
- **🐳 Full Docker Support**: Multiple deployment options
- **📊 Health Monitoring**: Built-in health checks and metrics
- **🔧 Environment Configuration**: Comprehensive environment variable support
- **📈 Performance Optimization**: Redis caching and async processing
- **🛡️ Security Enhancements**: Secure defaults and environment-based config

### 🧹 Code Quality
- Clean, production-ready codebase
- Environment-configurable settings
- Secure defaults and best practices
- Streamlined architecture
- Comprehensive documentation

## 🤝 Contributing

Contributions are welcome! Malaf is committed to open source and collaborative development in alignment with fair code principles.

**Guidelines:**
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

**Please Note:**
- Ensure contributions respect the licenses of integrated components
- Document any new third-party dependencies in [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md)
- Maintain non-commercial, research-focused intent
- Follow Django and Python best practices

## 📄 License & Fair Code Principles

### Project License

**Malaf Core Code:** MIT License (see [LICENSE](LICENSE))

**Project Philosophy:** Malaf is committed to **fair code** and **open data principles**, ensuring accessibility for research while respecting the licenses of integrated components.

### Integrated Components

Malaf combines several open-source components with different licenses:

| Component | License | Restriction |
|-----------|---------|-------------|
| Malaf Core | MIT | Permissive |
| Morpheus | MPL-2.0 | Attribution required |
| pycollatinus | GPL-3.0 | Copyleft (derivatives must be GPL) |
| Greek Forms Data | CC BY-NC 4.0 | **Non-commercial only** |

### Usage Rights

**✅ Permitted Uses:**
- Academic research and scholarly work
- Educational purposes
- Non-commercial applications
- Open source development
- Personal study and learning

**❌ Restricted Uses:**
- Commercial applications (due to CC BY-NC 4.0 and GPL-3.0)
- Proprietary closed-source derivatives (due to GPL-3.0)

**📖 Citation Required:** If you use Malaf in academic work, please cite both Malaf and the relevant integrated components (Morpheus, pycollatinus, LemmatizedAncientGreekXML).

**📄 Full Details:** See [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md) for complete licensing information, citation guidelines, and compliance requirements.

## 🔗 Third-Party Components and Acknowledgments

Malaf integrates several open-source projects and data sources:

### Morpheus Morphological Analysis Engine

[Morpheus](https://github.com/perseids-tools/morpheus) - Comprehensive morphological parsing for Ancient Greek and Latin

- **License**: MPL-2.0 (Mozilla Public License 2.0)
- **Repository**: [perseids-tools/morpheus](https://github.com/perseids-tools/morpheus)
- **Original Project**: [Perseus Digital Library](http://www.perseus.tufts.edu/)
- **Features**: All possible inflected forms, detailed grammatical analysis, disambiguation support

### pycollatinus

[pycollatinus](https://github.com/PonteIneptique/collatinus-python) - Latin morphological analyzer and lemmatizer

- **License**: GPL-3.0
- **Repository**: [PonteIneptique/collatinus-python](https://github.com/PonteIneptique/collatinus-python)
- **Original**: [Collatinus](https://github.com/biblissima/collatinus)
- **Features**: Latin declension, conjugation, comprehensive paradigm generation

### LemmatizedAncientGreekXML

[LemmatizedAncientGreekXML](https://github.com/gcelano/LemmatizedAncientGreekXML) - Ancient Greek corpus with morphological annotations

- **License**: CC BY-NC 4.0 (Creative Commons Attribution-NonCommercial 4.0)
- **Repository**: [gcelano/LemmatizedAncientGreekXML](https://github.com/gcelano/LemmatizedAncientGreekXML)
- **Author**: Giuseppe Celano
- **Usage**: Provides attested forms database for Greek lemmas (42,771 lemmas, 252,503 forms)
- **Integration**: Local copy of `uniqueTokens` in `greek_forms_project/`

**📄 Full acknowledgments and licensing details:** See [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md)

## 🆘 Support

- **Documentation**: Check this README and inline code comments
- **Issues**: Report bugs and request features via GitHub Issues
- **Health Check**: Visit `/health/` endpoint for system status