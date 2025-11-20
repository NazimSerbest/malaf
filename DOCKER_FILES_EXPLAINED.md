# Docker Files Reference

This document explains the Docker configuration files in the Malaf project.

## Docker Files Overview

### Dockerfile
**Location:** `Dockerfile`  
**Description:** Optimized multi-stage production Dockerfile  
**Image Size:** ~500-600MB (optimized)  
**Features:**
- Multi-stage build for smaller final image
- Non-root user for security
- Health checks built-in
- Proper Morpheus integration
- Configurable via environment variables

**Usage:**
```bash
docker build -t malaf:latest .
```

## Docker Compose Files

### 1. docker-compose-simple.yml
**Best for:** Development, Testing, Quick Demos

**Services:**
- Django (with runserver)
- Redis
- SQLite database

**Port:** 8080

**Start:**
```bash
docker-compose -f docker-compose-simple.yml up --build
```

**Access:**
- Application: http://localhost:8080/admin/
- Health: http://localhost:8080/health/

---

### 2. docker-compose.prod.yml
**Best for:** Production Deployment

**Services:**
- Django (Gunicorn, optimized)
- PostgreSQL database
- Redis (with persistence)
- Nginx reverse proxy
- Celery workers
- Celery beat

**Ports:** 80, 443

**Start:**
```bash
# Configure environment first
cp .env.example .env
nano .env

# Start services
docker-compose -f docker-compose.prod.yml up --build -d

# Create superuser
docker exec -it malaf-web-prod python manage.py createsuperuser
```

**Access:**
- Application: http://localhost/admin/
- Health: http://localhost/health/

---

### 3. docker-compose.yml
**Best for:** Full Feature Testing, Monitoring

**Services:**
- All production services plus:
- Prometheus (metrics)
- Grafana (dashboards)
- Flower (Celery monitoring)

**Additional Ports:** 3000 (Grafana), 5555 (Flower), 9090 (Prometheus)

**Start:**
```bash
docker-compose up --build
```

**Access:**
- Application: http://localhost:8000/admin/
- Grafana: http://localhost:3000 (admin/admin)
- Flower: http://localhost:5555
- Prometheus: http://localhost:9090

---

## Comparison Table

| Feature | Simple | Production | Full |
|---------|--------|------------|------|
| Database | SQLite | PostgreSQL | PostgreSQL |
| Cache | Redis | Redis (persistent) | Redis (persistent) |
| Web Server | runserver | Gunicorn + Nginx | Gunicorn + Nginx |
| Workers | No | Celery | Celery |
| Monitoring | No | Logs only | Grafana + Prometheus |
| SSL Support | No | Yes | Yes |
| **Use Case** | Development | Production | Testing/Staging |
| **Setup Time** | < 1 min | 3-5 min | 5-10 min |
| **Resource Usage** | Low | Medium | High |

## Environment Configuration

All compose files support environment variable configuration via `.env` file.

**Key Variables:**
```bash
# Required for production
SECRET_KEY=your-secret-key
POSTGRES_PASSWORD=secure-password
ALLOWED_HOSTS=yourdomain.com

# Optional
DEBUG=False
MORPHEUS_PATH=/app/morpheus
REDIS_URL=redis://redis:6379/1
```

See `.env.example` for complete list.

## Morpheus Integration

All Docker configurations include the **consolidated Morpheus** installation:

**Structure:**
```
morpheus/
├── bin/
│   └── cruncher       # Morpheus binary
└── stemlib/
    ├── Greek/         # Greek stem library
    └── Latin/         # Latin stem library
```

**Environment Variables:**
- `MORPHEUS_PATH=/app/morpheus`
- `MORPHEUS_BIN=/app/morpheus/bin/cruncher`
- `MORPHEUS_LIB=/app/morpheus/stemlib`

These are automatically set in Docker containers and configurable for local development.

## File Changes from Previous Versions

### Consolidated (v0.4)
- ✅ `Dockerfile` - Optimized multi-stage build
- ✅ `docker-compose-simple.yml` - Development setup
- ✅ `docker-compose.prod.yml` - Production setup
- ✅ `docker-compose.yml` - Full stack with monitoring

### Moved to Legacy
- `Dockerfile.original` - Original basic Dockerfile
- `docker-compose-minimal.yml` - Rarely used minimal setup

## Quick Start Guide

### Development
```bash
docker-compose -f docker-compose-simple.yml up
```

### Production
```bash
# 1. Configure
cp .env.example .env
nano .env  # Set SECRET_KEY, POSTGRES_PASSWORD, etc.

# 2. Deploy
docker-compose -f docker-compose.prod.yml up -d

# 3. Setup
docker exec -it malaf-web-prod python manage.py migrate
docker exec -it malaf-web-prod python manage.py createsuperuser
docker exec -it malaf-web-prod python manage.py collectstatic --noinput
```

### Full Stack (Testing)
```bash
docker-compose up -d
# Access monitoring at http://localhost:3000
```

## Troubleshooting

**Issue: Morpheus not working**
```bash
# Check Morpheus installation
docker exec -it malaf-web-prod ls -la /app/morpheus/bin/
docker exec -it malaf-web-prod /app/morpheus/bin/cruncher --version
```

**Issue: Port already in use**
```bash
# Change ports in .env or docker-compose file
NGINX_HTTP_PORT=8080
NGINX_HTTPS_PORT=8443
```

**Issue: Database connection failed**
```bash
# Check if PostgreSQL is running
docker-compose -f docker-compose.prod.yml ps postgres
docker-compose -f docker-compose.prod.yml logs postgres
```

## Best Practices

1. **Development:** Use `docker-compose-simple.yml`
2. **Production:** Use `docker-compose.prod.yml` with `.env` configuration
3. **Monitoring:** Use `docker-compose.yml` for full observability
4. **Security:** Always set strong `SECRET_KEY` and `POSTGRES_PASSWORD`
5. **Updates:** Rebuild images after code changes: `docker-compose build`

---

**For detailed deployment instructions, see [DOCKER_DEPLOYMENT_GUIDE.md](DOCKER_DEPLOYMENT_GUIDE.md)**





