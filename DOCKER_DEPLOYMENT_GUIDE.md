# Docker Deployment Guide for Malaf

Complete guide for deploying Malaf using Docker in development, staging, and production environments.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Quick Start Options](#quick-start-options)
- [Production Deployment](#production-deployment)
- [Configuration](#configuration)
- [Optimization Tips](#optimization-tips)
- [Troubleshooting](#troubleshooting)
- [Maintenance](#maintenance)

## Prerequisites

### Required Software

- **Docker**: 20.10+ ([Install Docker](https://docs.docker.com/get-docker/))
- **Docker Compose**: 2.0+ ([Install Docker Compose](https://docs.docker.com/compose/install/))

### System Requirements

**Minimum (Development):**
- 2 CPU cores
- 4 GB RAM
- 10 GB disk space

**Recommended (Production):**
- 4+ CPU cores
- 8+ GB RAM
- 50+ GB disk space (depending on media/data volume)

## Quick Start Options

### Option 1: Simple Setup (SQLite + Redis)

Best for: **Development, Testing, Quick Demos**

```bash
# 1. Clone the repository
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# 2. Start services
docker-compose -f docker-compose-simple.yml up --build

# 3. Access the application
# URL: http://localhost:8080/admin/
# Health Check: http://localhost:8080/health/
```

**Features:**
- ✅ Minimal setup (2 containers)
- ✅ SQLite database (no external DB)
- ✅ Redis for caching
- ✅ Development mode enabled
- ⚠️ Not for production use

### Option 2: Full Stack (PostgreSQL + Monitoring)

Best for: **Production, Staging, Full Feature Testing**

```bash
# 1. Clone and setup
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# 2. Configure environment
cp .env.example .env
# Edit .env with your settings (see Configuration section)

# 3. Build and start
docker-compose -f docker-compose.prod.yml up --build -d

# 4. Create superuser
docker exec -it malaf-web-prod python manage.py createsuperuser

# 5. Access services
# Application: http://localhost/admin/
# Grafana: http://localhost:3000 (admin/admin)
# Flower (Celery): http://localhost:5555
```

**Features:**
- ✅ PostgreSQL database
- ✅ Redis caching
- ✅ Nginx reverse proxy
- ✅ Celery for background tasks
- ✅ Prometheus + Grafana monitoring
- ✅ Production-ready

### Option 3: Minimal (Django Only)

Best for: **Local Development, Debugging**

```bash
docker-compose -f docker-compose-minimal.yml up --build
# URL: http://localhost:8000/admin/
```

## Production Deployment

### Step 1: Server Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER

# Install Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Verify installation
docker --version
docker-compose --version
```

### Step 2: Application Setup

```bash
# 1. Clone repository
git clone https://github.com/NazimSerbest/malaf.git
cd malaf

# 2. Configure environment
cp .env.example .env
nano .env  # Edit with production values
```

**Critical Environment Variables:**

```bash
# REQUIRED - Change these!
SECRET_KEY=generate-a-secure-random-key-here
POSTGRES_PASSWORD=use-a-strong-password
MALAF_ADMIN_PASSWORD=secure-admin-password

# Your domain
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com,localhost

# Production settings
DEBUG=False
DJANGO_ENV=production
```

**Generate SECRET_KEY:**

```bash
# Option 1: Using Python
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Option 2: Using OpenSSL
openssl rand -base64 50
```

### Step 3: Build and Deploy

```bash
# 1. Build optimized image
docker-compose -f docker-compose.prod.yml build --no-cache

# 2. Start services
docker-compose -f docker-compose.prod.yml up -d

# 3. Run migrations
docker exec -it malaf-web-prod python manage.py migrate

# 4. Create superuser
docker exec -it malaf-web-prod python manage.py createsuperuser

# 5. Collect static files
docker exec -it malaf-web-prod python manage.py collectstatic --noinput

# 6. Verify health
docker-compose -f docker-compose.prod.yml ps
curl http://localhost/health/
```

### Step 4: SSL/HTTPS Setup

**Option A: Using Let's Encrypt (Recommended)**

```bash
# 1. Install certbot
sudo apt install certbot python3-certbot-nginx

# 2. Get certificate
sudo certbot certonly --standalone -d yourdomain.com

# 3. Copy certificates
sudo cp /etc/letsencrypt/live/yourdomain.com/fullchain.pem ./ssl/
sudo cp /etc/letsencrypt/live/yourdomain.com/privkey.pem ./ssl/

# 4. Update nginx.conf with SSL configuration

# 5. Restart nginx
docker-compose -f docker-compose.prod.yml restart nginx
```

**Option B: Using Self-Signed Certificate (Development)**

```bash
# Generate certificate
mkdir -p ssl
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout ssl/privkey.pem -out ssl/fullchain.pem

# Restart nginx
docker-compose -f docker-compose.prod.yml restart nginx
```

## Configuration

### Environment Variables Reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `SECRET_KEY` | Yes* | - | Django secret key |
| `DEBUG` | No | False | Debug mode |
| `ALLOWED_HOSTS` | Yes | localhost | Allowed hostnames |
| `DATABASE_URL` | Yes* | - | Database connection string |
| `POSTGRES_DB` | Yes* | malaf | PostgreSQL database name |
| `POSTGRES_USER` | Yes* | malaf | PostgreSQL username |
| `POSTGRES_PASSWORD` | Yes | - | PostgreSQL password |
| `REDIS_URL` | No | redis://redis:6379/1 | Redis connection |
| `CELERY_BROKER_URL` | No | redis://redis:6379/3 | Celery broker |
| `MALAF_ADMIN_PASSWORD` | No | - | Auto-create admin password |

\* Required for production deployment

### Docker Compose Files Comparison

| File | Database | Cache | Workers | Monitoring | Use Case |
|------|----------|-------|---------|------------|----------|
| `docker-compose-simple.yml` | SQLite | Redis | No | No | Development |
| `docker-compose-minimal.yml` | SQLite | No | No | No | Quick testing |
| `docker-compose.yml` | PostgreSQL | Redis | Yes | Yes | Full stack |
| `docker-compose.prod.yml` | PostgreSQL | Redis | Yes | No | Production |

## Optimization Tips

### 1. Docker Image Optimization

**Use Multi-Stage Build (Included):**

The optimized `Dockerfile.optimized` uses multi-stage builds to reduce image size by ~40%.

```bash
# Build with optimized Dockerfile
docker build -f Dockerfile.optimized -t malaf:optimized .

# Check image size
docker images malaf
```

**Expected Image Size:**
- Standard: ~800-900 MB
- Optimized: ~500-600 MB

### 2. Performance Tuning

**Gunicorn Workers:**

Adjust workers based on CPU cores:
```bash
# Formula: (2 x CPU_CORES) + 1
# For 4 cores: 9 workers
docker exec malaf-web-prod \
  gunicorn --workers 9 --threads 2 --bind 0.0.0.0:8000 malaf.wsgi
```

**Redis Memory:**

Limit Redis memory in `docker-compose.prod.yml`:
```yaml
redis:
  command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
```

**PostgreSQL:**

Tune PostgreSQL for your workload:
```yaml
postgres:
  command: postgres -c shared_buffers=256MB -c max_connections=200
```

### 3. Resource Limits

Add resource limits to prevent container overconsumption:

```yaml
services:
  web:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
        reservations:
          cpus: '1'
          memory: 1G
```

### 4. Caching Strategy

**Enable persistent Redis:**

```yaml
redis:
  command: redis-server --appendonly yes --save 60 1000
  volumes:
    - redis_data:/data
```

**Django caching:**

Already configured in `settings.py` to use Redis for:
- Session storage
- Cache framework
- Celery results

## Troubleshooting

### Common Issues

**Issue: Container won't start**

```bash
# Check logs
docker-compose -f docker-compose.prod.yml logs web

# Check container status
docker ps -a

# Restart specific service
docker-compose -f docker-compose.prod.yml restart web
```

**Issue: Database connection error**

```bash
# Verify PostgreSQL is running
docker exec malaf-postgres-prod pg_isready -U malaf

# Check network connectivity
docker network inspect malaf_malaf-network

# Reset database (⚠️ destroys data)
docker-compose -f docker-compose.prod.yml down -v
docker-compose -f docker-compose.prod.yml up -d
```

**Issue: Static files not loading**

```bash
# Collect static files
docker exec malaf-web-prod python manage.py collectstatic --noinput

# Verify nginx volume mount
docker inspect malaf-nginx-prod | grep Mounts

# Check nginx logs
docker logs malaf-nginx-prod
```

**Issue: High memory usage**

```bash
# Check resource usage
docker stats

# Reduce Gunicorn workers
# Edit docker-compose.prod.yml:
command: gunicorn --workers 2 --bind 0.0.0.0:8000 malaf.wsgi

# Limit Redis memory
# Add to redis command:
command: redis-server --maxmemory 256mb
```

### Health Checks

```bash
# Application health
curl http://localhost/health/
curl http://localhost/health/detailed/

# Service health
docker-compose -f docker-compose.prod.yml ps

# Database health
docker exec malaf-postgres-prod pg_isready -U malaf

# Redis health
docker exec malaf-redis-prod redis-cli ping
```

## Maintenance

### Backup and Restore

**Database Backup:**

```bash
# Backup PostgreSQL
docker exec malaf-postgres-prod pg_dump -U malaf malaf > backup_$(date +%Y%m%d).sql

# Backup with compression
docker exec malaf-postgres-prod pg_dump -U malaf malaf | gzip > backup_$(date +%Y%m%d).sql.gz
```

**Restore Database:**

```bash
# Restore from backup
docker exec -i malaf-postgres-prod psql -U malaf malaf < backup_20251024.sql

# Restore from compressed backup
gunzip -c backup_20251024.sql.gz | docker exec -i malaf-postgres-prod psql -U malaf malaf
```

**Media Files Backup:**

```bash
# Backup media files
tar -czf media_backup_$(date +%Y%m%d).tar.gz ./media/

# Restore media files
tar -xzf media_backup_20251024.tar.gz
```

### Updates and Upgrades

**Update Application:**

```bash
# 1. Pull latest code
git pull origin main

# 2. Rebuild images
docker-compose -f docker-compose.prod.yml build --no-cache

# 3. Stop services
docker-compose -f docker-compose.prod.yml down

# 4. Start with new images
docker-compose -f docker-compose.prod.yml up -d

# 5. Run migrations
docker exec malaf-web-prod python manage.py migrate

# 6. Collect static files
docker exec malaf-web-prod python manage.py collectstatic --noinput
```

**Update Docker Images:**

```bash
# Pull latest base images
docker-compose -f docker-compose.prod.yml pull

# Rebuild
docker-compose -f docker-compose.prod.yml build
docker-compose -f docker-compose.prod.yml up -d
```

### Log Management

**View Logs:**

```bash
# All services
docker-compose -f docker-compose.prod.yml logs -f

# Specific service
docker-compose -f docker-compose.prod.yml logs -f web

# Last 100 lines
docker-compose -f docker-compose.prod.yml logs --tail=100 web
```

**Log Rotation:**

Automatic log rotation is configured in `docker-compose.prod.yml`:

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

### Monitoring

**Container Stats:**

```bash
# Real-time stats
docker stats

# Specific container
docker stats malaf-web-prod
```

**Disk Usage:**

```bash
# Docker disk usage
docker system df

# Cleanup unused data
docker system prune -a --volumes
```

## Security Best Practices

1. **Never commit `.env` file to Git**
2. **Use strong passwords** for all services
3. **Enable HTTPS** in production
4. **Keep Docker images updated** regularly
5. **Limit container resources** to prevent DoS
6. **Use non-root user** in containers (already configured)
7. **Enable firewall** and allow only necessary ports
8. **Regular backups** of database and media files
9. **Monitor logs** for suspicious activity
10. **Use secrets management** for sensitive data in production

## Support and Resources

- **GitHub Repository**: https://github.com/NazimSerbest/malaf
- **Issues**: https://github.com/NazimSerbest/malaf/issues
- **Docker Documentation**: https://docs.docker.com/
- **Django Documentation**: https://docs.djangoproject.com/

---

**Last Updated**: October 24, 2025  
**Version**: 0.4





