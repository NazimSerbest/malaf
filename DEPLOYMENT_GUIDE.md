# Malaf 0.1 Deployment Guide

This guide covers the deployment of Malaf with comprehensive performance improvements, monitoring, and automation.

## Table of Contents

1. [Overview](#overview)
2. [Performance Improvements](#performance-improvements)
3. [Prerequisites](#prerequisites)
4. [Deployment Options](#deployment-options)
5. [Configuration](#configuration)
6. [Monitoring](#monitoring)
7. [Maintenance](#maintenance)
8. [Troubleshooting](#troubleshooting)

## Overview

Malaf 0.1 includes the following performance improvements and monitoring features:

- **Redis Caching**: Intelligent caching with automatic invalidation
- **Async Processing**: Celery workers for background tasks
- **Database Optimization**: Connection pooling and query optimization
- **Comprehensive Monitoring**: Health checks, metrics, and alerting
- **Automated Deployment**: Scripts for easy deployment and updates
- **Container Support**: Docker and Docker Compose configurations

## Performance Improvements

### 1. Redis Caching
- Intelligent cache invalidation based on model changes
- Configurable cache timeouts and prefixes
- Cache statistics and health monitoring
- Automatic serialization/deserialization

### 2. Async Processing
- Large CSV imports/exports handled asynchronously
- Batch tag processing without blocking the web server
- Background cleanup and maintenance tasks
- Task progress tracking and status monitoring

### 3. Database Optimization
- Connection pooling for better resource utilization
- Query optimization with select_related and prefetch_related
- Database health monitoring
- Slow query detection and logging

### 4. Monitoring and Alerting
- Real-time system metrics collection
- Health check endpoints
- Automated alerting for critical issues
- Performance dashboards

## Prerequisites

### System Requirements
- Ubuntu 20.04+ or similar Linux distribution
- Python 3.11+
- Redis 7.0+
- PostgreSQL 13+ (optional, for production)
- Nginx (for production)
- Supervisor (for process management)

### Software Dependencies
```bash
# Install system packages
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv redis-server supervisor nginx git curl htop

# Install Docker (for containerized deployment)
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh
sudo usermod -aG docker $USER
```

## Deployment Options

### Option 1: Automated Script Deployment

The easiest way to deploy Malaf is using the provided deployment script:

```bash
# Make the script executable
chmod +x deploy.sh

# Full deployment
./deploy.sh deploy

# Update existing deployment
./deploy.sh update

# Health check
./deploy.sh health

# Create backup
./deploy.sh backup
```

### Option 2: Docker Compose Deployment

For containerized deployment:

```bash
# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Update services
docker-compose pull
docker-compose up -d
```

### Option 3: Manual Deployment

For custom deployments, follow these steps:

1. **Setup Redis**
```bash
sudo systemctl start redis-server
sudo systemctl enable redis-server
```

2. **Setup Python Environment**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. **Setup Database**
```bash
python manage.py migrate
python manage.py collectstatic --noinput
```

4. **Start Celery Workers**
```bash
celery -A malaf worker --loglevel=info --concurrency=4
celery -A malaf beat --loglevel=info
```

5. **Start Django Application**
```bash
gunicorn --bind 0.0.0.0:8000 --workers 4 malaf.wsgi:application
```

## Configuration

### Environment Variables

Create a `.env` file with the following variables:

```bash
# Django Settings
DEBUG=False
SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1,your-domain.com

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/malaf

# Redis
REDIS_URL=redis://localhost:6379/1

# Celery
CELERY_BROKER_URL=redis://localhost:6379/3
CELERY_RESULT_BACKEND=redis://localhost:6379/4

# Monitoring
MONITORING_ENABLED=True
SEND_CRITICAL_ALERTS=True
```

### Redis Configuration

The deployment script automatically configures Redis, but you can customize it:

```bash
# Edit Redis configuration
sudo nano /etc/redis/redis.conf

# Key settings for Malaf:
maxmemory 256mb
maxmemory-policy allkeys-lru
appendonly yes
```

### Celery Configuration

Celery is configured in `malaf/celery.py`. Key settings:

```python
# Worker concurrency
CELERY_WORKER_CONCURRENCY = 4

# Task routing
task_routes = {
    'core.tasks.import_export.*': {'queue': 'import_export'},
    'core.tasks.batch_processing.*': {'queue': 'batch_processing'},
}
```

## Monitoring

### Health Check Endpoints

- **Basic Health Check**: `GET /health/`
- **Detailed Health Check**: `GET /health/detailed/`
- **System Metrics**: `GET /health/metrics/`
- **Cache Statistics**: `GET /health/cache/`
- **Recent Alerts**: `GET /health/alerts/`

### Monitoring Dashboards

After deployment, you can access:

- **Grafana**: http://localhost:3000 (admin/admin)
- **Prometheus**: http://localhost:9090
- **Flower (Celery)**: http://localhost:5555

### Alerting

The system automatically monitors:

- CPU usage (>80% warning, >90% critical)
- Memory usage (>85% warning, >90% critical)
- Disk usage (>90% critical)
- Cache hit rate (<70% warning)
- Database connection health
- Service availability

### Metrics Collection

Metrics are collected every 5 minutes and include:

- System resources (CPU, memory, disk)
- Database performance
- Cache statistics
- Application metrics
- Task queue status

## Maintenance

### Regular Maintenance Tasks

1. **Database Backup**
```bash
# Automatic daily backups are configured
# Manual backup:
./deploy.sh backup
```

2. **Cache Management**
```bash
# Clear cache (if needed)
redis-cli FLUSHALL

# Monitor cache usage
redis-cli INFO memory
```

3. **Log Rotation**
```bash
# Logs are automatically rotated
# Check log sizes:
du -sh logs/*
```

4. **Performance Monitoring**
```bash
# Check system health
curl http://localhost/health/

# View recent alerts
curl http://localhost/health/alerts/
```

### Updates

To update the application:

```bash
# Using deployment script
./deploy.sh update

# Using Docker Compose
docker-compose pull
docker-compose up -d
```

### Scaling

To scale the application:

1. **Increase Celery Workers**
```bash
# Edit supervisor configuration
sudo nano /etc/supervisor/conf.d/malaf.conf

# Increase concurrency
command=/path/to/venv/bin/celery -A malaf worker --loglevel=info --concurrency=8
```

2. **Add More Gunicorn Workers**
```bash
# Edit supervisor configuration
command=/path/to/venv/bin/gunicorn --workers 8 --bind 127.0.0.1:8000 malaf.wsgi:application
```

3. **Load Balancing**
```bash
# Configure Nginx for multiple backend servers
upstream django {
    server 127.0.0.1:8000;
    server 127.0.0.1:8001;
    server 127.0.0.1:8002;
}
```

## Troubleshooting

### Common Issues

1. **Redis Connection Issues**
```bash
# Check Redis status
sudo systemctl status redis-server

# Test Redis connection
redis-cli ping

# Check Redis logs
sudo tail -f /var/log/redis/redis-server.log
```

2. **Celery Worker Issues**
```bash
# Check Celery status
sudo supervisorctl status malaf-celery

# View Celery logs
sudo tail -f /opt/malaf/logs/celery.log

# Restart Celery
sudo supervisorctl restart malaf-celery
```

3. **Database Issues**
```bash
# Check database connection
python manage.py dbshell

# Run database health check
curl http://localhost/health/detailed/
```

4. **Performance Issues**
```bash
# Check system resources
htop

# Monitor cache hit rate
curl http://localhost/health/cache/

# Check slow queries
tail -f logs/performance.log
```

### Log Files

Important log files:

- **Application Logs**: `logs/django.log`
- **Performance Logs**: `logs/performance.log`
- **Error Logs**: `logs/errors.log`
- **Celery Logs**: `logs/celery.log`
- **Nginx Logs**: `/var/log/nginx/access.log`
- **Redis Logs**: `/var/log/redis/redis-server.log`

### Performance Tuning

1. **Cache Optimization**
```python
# Adjust cache timeouts in settings.py
CACHE_DEFAULT_TIMEOUT = 600  # 10 minutes

# Monitor cache hit rate
# Target: >70% for good performance
```

2. **Database Optimization**
```python
# Use select_related and prefetch_related
queryset = Model.objects.select_related('related_model').prefetch_related('many_to_many')

# Monitor slow queries
# Check logs/performance.log for queries >1 second
```

3. **Celery Optimization**
```python
# Adjust worker concurrency based on CPU cores
CELERY_WORKER_CONCURRENCY = cpu_cores * 2

# Monitor task queue
# Check Flower dashboard for queue length
```

## Security Considerations

1. **Change Default Passwords**
   - Django admin password
   - Database passwords
   - Redis password (if configured)

2. **Enable HTTPS**
   - Configure SSL certificates
   - Update ALLOWED_HOSTS
   - Enable security headers

3. **Firewall Configuration**
   - Only expose necessary ports
   - Use rate limiting
   - Monitor access logs

4. **Regular Updates**
   - Keep dependencies updated
   - Monitor security advisories
   - Regular security audits

## Support

For issues and questions:

1. Check the troubleshooting section
2. Review log files
3. Check health endpoints
4. Monitor system resources
5. Contact the development team

## Performance Benchmarks

Expected performance with the implemented optimizations:

- **Response Time**: <200ms for cached requests
- **Throughput**: 1000+ requests/second
- **Cache Hit Rate**: >70%
- **Database Queries**: <50ms average
- **Memory Usage**: <2GB for typical deployment
- **CPU Usage**: <50% under normal load

Monitor these metrics using the provided endpoints and adjust configuration as needed.
