#!/bin/bash

# Malaf 0.1 Deployment Script
# This script automates the deployment of the Malaf application with Redis, Celery, and monitoring

set -e  # Exit on any error

# Configuration
PROJECT_NAME="malaf"
PROJECT_DIR="/opt/malaf"
VENV_DIR="$PROJECT_DIR/venv"
LOG_DIR="$PROJECT_DIR/logs"
BACKUP_DIR="$PROJECT_DIR/backups"
REDIS_CONF="/etc/redis/redis.conf"
SUPERVISOR_CONF="/etc/supervisor/conf.d/malaf.conf"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging function
log() {
    echo -e "${GREEN}[$(date +'%Y-%m-%d %H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date +'%Y-%m-%d %H:%M:%S')] WARNING: $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%Y-%m-%d %H:%M:%S')] ERROR: $1${NC}"
    exit 1
}

# Check if running as root
check_root() {
    if [[ $EUID -eq 0 ]]; then
        error "This script should not be run as root"
    fi
}

# Install system dependencies
install_system_deps() {
    log "Installing system dependencies..."
    
    # Update package list
    sudo apt-get update
    
    # Install required packages
    sudo apt-get install -y \
        python3 \
        python3-pip \
        python3-venv \
        redis-server \
        supervisor \
        nginx \
        git \
        curl \
        htop \
        iotop \
        nethogs \
        tree \
        unzip \
        wget \
        build-essential \
        libssl-dev \
        libffi-dev \
        python3-dev
    
    log "System dependencies installed successfully"
}

# Setup Redis
setup_redis() {
    log "Setting up Redis..."
    
    # Create Redis configuration
    sudo tee $REDIS_CONF > /dev/null <<EOF
# Redis configuration for Malaf
bind 127.0.0.1
port 6379
timeout 300
tcp-keepalive 60
loglevel notice
logfile /var/log/redis/redis-server.log
databases 16
save 900 1
save 300 10
save 60 10000
stop-writes-on-bgsave-error yes
rdbcompression yes
rdbchecksum yes
dbfilename dump.rdb
dir /var/lib/redis
maxmemory 256mb
maxmemory-policy allkeys-lru
appendonly yes
appendfilename "appendonly.aof"
appendfsync everysec
no-appendfsync-on-rewrite no
auto-aof-rewrite-percentage 100
auto-aof-rewrite-min-size 64mb
EOF
    
    # Create log directory
    sudo mkdir -p /var/log/redis
    sudo chown redis:redis /var/log/redis
    
    # Restart Redis
    sudo systemctl restart redis-server
    sudo systemctl enable redis-server
    
    # Test Redis connection
    if redis-cli ping | grep -q "PONG"; then
        log "Redis setup completed successfully"
    else
        error "Redis setup failed"
    fi
}

# Setup project directory
setup_project() {
    log "Setting up project directory..."
    
    # Create project directory
    sudo mkdir -p $PROJECT_DIR
    sudo chown $USER:$USER $PROJECT_DIR
    
    # Create necessary directories
    mkdir -p $LOG_DIR $BACKUP_DIR
    
    # Clone or copy project files
    if [ -d ".git" ]; then
        # If running from git repository
        cp -r . $PROJECT_DIR/
    else
        error "Please run this script from the project directory"
    fi
    
    # Set proper permissions
    chmod +x $PROJECT_DIR/deploy.sh
    chmod +x $PROJECT_DIR/manage.py
    
    log "Project directory setup completed"
}

# Setup Python virtual environment
setup_venv() {
    log "Setting up Python virtual environment..."
    
    cd $PROJECT_DIR
    
    # Create virtual environment
    python3 -m venv $VENV_DIR
    
    # Activate virtual environment
    source $VENV_DIR/bin/activate
    
    # Upgrade pip
    pip install --upgrade pip
    
    # Install Python dependencies
    pip install -r requirements.txt
    
    log "Virtual environment setup completed"
}

# Setup database
setup_database() {
    log "Setting up database..."
    
    cd $PROJECT_DIR
    source $VENV_DIR/bin/activate
    
    # Run migrations
    python manage.py migrate
    
    # Create superuser if it doesn't exist
    if ! python manage.py shell -c "from django.contrib.auth.models import User; User.objects.filter(is_superuser=True).exists()" 2>/dev/null; then
        log "Creating superuser..."
        python manage.py createsuperuser --noinput || true
    fi
    
    # Collect static files
    python manage.py collectstatic --noinput
    
    log "Database setup completed"
}

# Setup Supervisor
setup_supervisor() {
    log "Setting up Supervisor..."
    
    # Create supervisor configuration
    sudo tee $SUPERVISOR_CONF > /dev/null <<EOF
[program:malaf-gunicorn]
command=$VENV_DIR/bin/gunicorn --workers 4 --bind 127.0.0.1:8000 malaf.wsgi:application
directory=$PROJECT_DIR
user=$USER
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$LOG_DIR/gunicorn.log
stderr_logfile=$LOG_DIR/gunicorn-error.log

[program:malaf-celery]
command=$VENV_DIR/bin/celery -A malaf worker --loglevel=info --concurrency=4
directory=$PROJECT_DIR
user=$USER
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$LOG_DIR/celery.log
stderr_logfile=$LOG_DIR/celery-error.log

[program:malaf-celerybeat]
command=$VENV_DIR/bin/celery -A malaf beat --loglevel=info
directory=$PROJECT_DIR
user=$USER
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=$LOG_DIR/celerybeat.log
stderr_logfile=$LOG_DIR/celerybeat-error.log

[group:malaf]
programs=malaf-gunicorn,malaf-celery,malaf-celerybeat
EOF
    
    # Reload supervisor configuration
    sudo supervisorctl reread
    sudo supervisorctl update
    
    # Start services
    sudo supervisorctl start malaf:*
    
    log "Supervisor setup completed"
}

# Setup Nginx
setup_nginx() {
    log "Setting up Nginx..."
    
    # Create Nginx configuration
    sudo tee /etc/nginx/sites-available/malaf > /dev/null <<EOF
server {
    listen 80;
    server_name localhost;
    
    client_max_body_size 100M;
    
    location /static/ {
        alias $PROJECT_DIR/staticfiles/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }
    
    location /media/ {
        alias $PROJECT_DIR/media/;
        expires 30d;
    }
    
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }
    
    # Health check endpoint
    location /health/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF
    
    # Enable site
    sudo ln -sf /etc/nginx/sites-available/malaf /etc/nginx/sites-enabled/
    sudo rm -f /etc/nginx/sites-enabled/default
    
    # Test Nginx configuration
    sudo nginx -t
    
    # Restart Nginx
    sudo systemctl restart nginx
    sudo systemctl enable nginx
    
    log "Nginx setup completed"
}

# Setup monitoring
setup_monitoring() {
    log "Setting up monitoring..."
    
    # Create monitoring script
    cat > $PROJECT_DIR/monitor.sh <<EOF
#!/bin/bash
# Monitoring script for Malaf

LOG_FILE="$LOG_DIR/monitoring.log"
ALERT_EMAIL="admin@example.com"

# Check Redis
if ! redis-cli ping > /dev/null 2>&1; then
    echo "\$(date): Redis is down!" >> \$LOG_FILE
    # Send alert email
    echo "Redis is down on \$(hostname)" | mail -s "Malaf Alert: Redis Down" \$ALERT_EMAIL
fi

# Check Django application
if ! curl -f http://localhost/health/ > /dev/null 2>&1; then
    echo "\$(date): Django application is down!" >> \$LOG_FILE
    echo "Django application is down on \$(hostname)" | mail -s "Malaf Alert: Django Down" \$ALERT_EMAIL
fi

# Check disk space
DISK_USAGE=\$(df / | tail -1 | awk '{print \$5}' | sed 's/%//')
if [ \$DISK_USAGE -gt 90 ]; then
    echo "\$(date): Disk usage is high: \${DISK_USAGE}%" >> \$LOG_FILE
    echo "Disk usage is high on \$(hostname): \${DISK_USAGE}%" | mail -s "Malaf Alert: High Disk Usage" \$ALERT_EMAIL
fi

# Check memory usage
MEMORY_USAGE=\$(free | grep Mem | awk '{printf("%.0f", \$3/\$2 * 100.0)}')
if [ \$MEMORY_USAGE -gt 85 ]; then
    echo "\$(date): Memory usage is high: \${MEMORY_USAGE}%" >> \$LOG_FILE
    echo "Memory usage is high on \$(hostname): \${MEMORY_USAGE}%" | mail -s "Malaf Alert: High Memory Usage" \$ALERT_EMAIL
fi
EOF
    
    chmod +x $PROJECT_DIR/monitor.sh
    
    # Add to crontab
    (crontab -l 2>/dev/null; echo "*/5 * * * * $PROJECT_DIR/monitor.sh") | crontab -
    
    log "Monitoring setup completed"
}

# Setup backup
setup_backup() {
    log "Setting up backup system..."
    
    # Create backup script
    cat > $PROJECT_DIR/backup.sh <<EOF
#!/bin/bash
# Backup script for Malaf

BACKUP_DIR="$BACKUP_DIR"
DATE=\$(date +%Y%m%d_%H%M%S)
DB_BACKUP="malaf_db_\${DATE}.sqlite3.gz"
FILES_BACKUP="malaf_files_\${DATE}.tar.gz"

cd $PROJECT_DIR

# Backup database
if [ -f db.sqlite3 ]; then
    gzip -c db.sqlite3 > "\$BACKUP_DIR/\$DB_BACKUP"
    echo "Database backed up: \$DB_BACKUP"
fi

# Backup media files
if [ -d media ]; then
    tar -czf "\$BACKUP_DIR/\$FILES_BACKUP" media/
    echo "Files backed up: \$FILES_BACKUP"
fi

# Keep only last 7 days of backups
find \$BACKUP_DIR -name "*.gz" -mtime +7 -delete

echo "Backup completed at \$(date)"
EOF
    
    chmod +x $PROJECT_DIR/backup.sh
    
    # Add to crontab (daily at 2 AM)
    (crontab -l 2>/dev/null; echo "0 2 * * * $PROJECT_DIR/backup.sh") | crontab -
    
    log "Backup system setup completed"
}

# Health check
health_check() {
    log "Performing health check..."
    
    # Check Redis
    if redis-cli ping | grep -q "PONG"; then
        log "✓ Redis is running"
    else
        error "✗ Redis is not running"
    fi
    
    # Check Django application
    if curl -f http://localhost/health/ > /dev/null 2>&1; then
        log "✓ Django application is running"
    else
        error "✗ Django application is not running"
    fi
    
    # Check Nginx
    if systemctl is-active --quiet nginx; then
        log "✓ Nginx is running"
    else
        error "✗ Nginx is not running"
    fi
    
    # Check Supervisor processes
    if supervisorctl status malaf:* | grep -q "RUNNING"; then
        log "✓ Supervisor processes are running"
    else
        error "✗ Some supervisor processes are not running"
    fi
    
    log "Health check completed successfully"
}

# Main deployment function
deploy() {
    log "Starting Malaf deployment..."
    
    check_root
    install_system_deps
    setup_redis
    setup_project
    setup_venv
    setup_database
    setup_supervisor
    setup_nginx
    setup_monitoring
    setup_backup
    
    # Wait a moment for services to start
    sleep 5
    
    health_check
    
    log "Deployment completed successfully!"
    log "Application is available at: http://localhost"
    log "Admin interface: http://localhost/admin"
    log "Health check: http://localhost/health/"
    log "Logs directory: $LOG_DIR"
    log "Backup directory: $BACKUP_DIR"
}

# Update function
update() {
    log "Updating Malaf application..."
    
    cd $PROJECT_DIR
    
    # Backup before update
    $PROJECT_DIR/backup.sh
    
    # Pull latest changes (if using git)
    if [ -d ".git" ]; then
        git pull origin main
    fi
    
    # Update dependencies
    source $VENV_DIR/bin/activate
    pip install -r requirements.txt
    
    # Run migrations
    python manage.py migrate
    
    # Collect static files
    python manage.py collectstatic --noinput
    
    # Restart services
    sudo supervisorctl restart malaf:*
    
    health_check
    
    log "Update completed successfully!"
}

# Show usage
usage() {
    echo "Usage: $0 {deploy|update|health|backup}"
    echo ""
    echo "Commands:"
    echo "  deploy  - Full deployment of the application"
    echo "  update  - Update existing deployment"
    echo "  health  - Perform health check"
    echo "  backup  - Create backup"
    echo ""
}

# Main script logic
case "$1" in
    deploy)
        deploy
        ;;
    update)
        update
        ;;
    health)
        health_check
        ;;
    backup)
        $PROJECT_DIR/backup.sh
        ;;
    *)
        usage
        exit 1
        ;;
esac
