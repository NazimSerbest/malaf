# Docker Deployment Guide for VPS

## Overview

This guide explains how to deploy the Malaf application on a VPS using Docker, with support for transferring an existing local SQLite database.

## Prerequisites

- Docker and Docker Compose installed on your VPS
- Your existing `db.sqlite3` file from local development
- All static files properly configured

## Deployment Options

### Option 1: Simple Development Setup (with migrations)
Use `docker-compose-simple.yml` for testing or development:
```bash
docker-compose -f docker-compose-simple.yml up --build
```
This runs migrations and is good for initial testing.

### Option 2: Production Setup (skip migrations)
Use `docker-compose-prod.yml` for production deployment with existing database:

```bash
# 1. Copy your existing database to the project directory
cp /path/to/your/local/db.sqlite3 ./db.sqlite3

# 2. Build and run in production mode
docker-compose -f docker-compose-prod.yml up --build -d
```

## Key Features for VPS Deployment

### 1. Migration Skipping
- The production setup includes `SKIP_MIGRATIONS=true` environment variable
- This prevents Django from running migrations that could interfere with your existing database schema
- Migrations are only collected and applied when you explicitly run them locally

### 2. Static Files Collection
- Static files are automatically collected during container startup
- The Dockerfile ensures all CSS, JS, and other static assets are properly gathered
- No need for Gunicorn to serve static files since they're collected at build/runtime

### 3. Database Mounting
- Your existing SQLite database is mounted as a volume: `./db.sqlite3:/app/db.sqlite3`
- The database persists across container restarts
- All your existing data (users, annotations, etc.) will be available

### 4. Production Configuration
- `DEBUG=False` for security
- Gunicorn WSGI server with optimized settings
- Health checks for monitoring
- Redis for caching and Celery backend
- Optional superuser creation (set `CREATE_SUPERUSER=true`)

## Environment Variables to Configure

Before deployment, update these in `docker-compose-prod.yml`:

```yaml
environment:
  - ALLOWED_HOSTS=your-domain.com,www.your-domain.com,your-server-ip
  - SECRET_KEY=your-actual-secret-key-here  # Generate a new one for production
```

## File Structure for Deployment

Ensure your VPS has these files:
```
/your/app/directory/
├── db.sqlite3                    # Your existing database
├── docker-compose-prod.yml       # Production compose file
├── Dockerfile                    # Docker build instructions
├── docker-entrypoint.sh          # Startup script
├── manage.py                     # Django management script
├── logs/                         # Log directory (created automatically)
├── media/                        # User uploaded files (created automatically)
├── staticfiles/                  # Collected static files (created automatically)
└── [all other project files...]
```

## Superuser Management

### Creating a Superuser
If you need to create an admin user for the Django admin interface:

1. **Automatic Creation**: Set `CREATE_SUPERUSER=true` in your environment variables
   - Username: `admin`
   - Email: `admin@example.com`
   - Password: `admin123`

2. **Manual Creation**: Access the running container and run:
   ```bash
   docker-compose -f docker-compose-prod.yml exec web python manage.py createsuperuser
   ```

### Accessing Admin Interface
- URL: `http://your-domain.com/admin/`
- Use the superuser credentials to log in

## Commands

### Start Production Services
```bash
docker-compose -f docker-compose-prod.yml up -d
```

### Stop Services
```bash
docker-compose -f docker-compose-prod.yml down
```

### View Logs
```bash
docker-compose -f docker-compose-prod.yml logs -f web
```

### Restart Services
```bash
docker-compose -f docker-compose-prod.yml restart
```

### Update Deployment
```bash
docker-compose -f docker-compose-prod.yml pull  # If using pre-built images
docker-compose -f docker-compose-prod.yml up --build -d
```

## Troubleshooting

### Database Issues
- Ensure `db.sqlite3` has correct permissions: `chmod 664 db.sqlite3`
- Check database is not corrupted: `sqlite3 db.sqlite3 "PRAGMA integrity_check;"`

### Static Files Not Loading
- Static files are collected automatically on startup
- Check `/app/staticfiles/` directory exists in container
- Verify static URL configuration in settings

### Container Won't Start
- Check logs: `docker-compose -f docker-compose-prod.yml logs web`
- Verify all environment variables are set
- Ensure Redis is healthy: `docker-compose -f docker-compose-prod.yml ps`

### Health Check Failing
- The health endpoint is at `/health/`
- Check Django is running: `docker-compose -f docker-compose-prod.yml exec web python manage.py check`

## Security Notes

- Change `SECRET_KEY` for production
- Set `DEBUG=False`
- Configure proper `ALLOWED_HOSTS`
- Consider using environment-specific settings files
- Set up proper SSL/TLS certificates
- Configure firewall rules for your VPS

## Performance Tuning

- Adjust Gunicorn workers based on your VPS resources
- Configure Redis memory limits if needed
- Set up log rotation for the logs directory
- Consider using external database (PostgreSQL) for better performance in production
