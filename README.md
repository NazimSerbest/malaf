# Malaf

A clean, optimized Django application for managing textual data with advanced admin interface features, CSV import/export functionality, and interactive data management tools.

[![Docker](https://img.shields.io/badge/Docker-Ready-blue.svg)](https://www.docker.com/)
[![Django](https://img.shields.io/badge/Django-5.2.4-green.svg)](https://www.djangoproject.com/)
[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)

## ✨ Features

- **Three Core Models**: PS (textual passages), Tag (phenomenon classification), and QU (questions/answers)
- **CSV Import/Export**: Full data import/export with column-based options
- **Interactive Import**: Review and handle duplicates with side-by-side comparison
- **Advanced Admin Interface**: Toggle functionality for PS table columns
- **Hyperlink Support**: URL fields in Tag table
- **Batch Tagging**: Automated tagging with logging
- **Import/Export Logging**: Track all data operations
- **Standoff Annotation System**: Modern annotation system for text tagging
- **Docker Ready**: Full containerization with multiple deployment options
- **Health Monitoring**: Built-in health checks and metrics
- **API Support**: RESTful API with Swagger documentation
- **Redis Caching**: High-performance caching with Redis
- **Background Tasks**: Celery integration for async processing

## Database Schema

### PS (Passages)
- **name**: Primary identifier with natural sorting
- **content_text**: Text content without markup
- **translations**: Binary field for translation data

### PS2 (Passage Details)
- **name**: Corresponds to PS record
- **editions**: Text field for edition data
- **commentaries**: Text field for commentary data

### Tag (Phenomenon Classification)
- **code**: Primary identifier
- **name**: Tag name
- **fileable_under**: Category classification
- **rgb**: Color code
- **url**: Hyperlink field

### QU (Questions)
- **name**: Question identifier
- **answer**: Answer content

### Annotation System
- **UnifiedAnnotation**: Modern standoff annotation system for all text-to-target relationships
  - **Source Types**: PS, QU, or Tag records
  - **Target Types**: Tag, PS, QU records, or Tag relationships
  - **Features**: Character offsets, confidence scores, annotation types (Manual/Semi-Auto/Auto)
  - **Metadata**: Creation/update tracking with user attribution

## 🚀 Quick Start

### Option 1: Docker (Recommended)

#### 🐳 Simple Docker Setup (SQLite + Redis)
```bash
# Clone the repository
git clone <repository-url>
cd malaf

# Build and run with SQLite (no external dependencies)
docker-compose -f docker-compose-simple.yml up --build

# Access the application
# URL: http://localhost:8080/admin/
# Health Check: http://localhost:8080/health/
```

#### 🐳 Full Docker Setup (PostgreSQL + Redis + Monitoring)
```bash
# Build and run all services
docker-compose up --build

# Access the application
# URL: http://localhost:8000/admin/
# Monitoring: http://localhost:3000 (Grafana)
# API Docs: http://localhost:8000/api/docs/
# Health Check: http://localhost:8000/health/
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
git clone <repository-url>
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
| **Full** | `docker-compose.yml` | PostgreSQL + Redis + Monitoring + Nginx | Production |
| **Minimal** | `docker-compose-minimal.yml` | Basic Django only | Quick testing |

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

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🆘 Support

- **Documentation**: Check this README and inline code comments
- **Issues**: Report bugs and request features via GitHub Issues
- **Health Check**: Visit `/health/` endpoint for system status