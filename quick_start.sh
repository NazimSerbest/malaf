#!/bin/bash

# Malaf 0.1 Quick Start Script
# This script sets up a local development environment with Redis, Celery, and monitoring

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[$(date +'%H:%M:%S')] $1${NC}"
}

warn() {
    echo -e "${YELLOW}[$(date +'%H:%M:%S')] WARNING: $1${NC}"
}

error() {
    echo -e "${RED}[$(date +'%H:%M:%S')] ERROR: $1${NC}"
    exit 1
}

# Check if we're in the right directory
if [ ! -f "manage.py" ]; then
    error "Please run this script from the project root directory"
fi

log "Starting Malaf 0.1 Quick Setup..."

# Check if Python 3.11+ is available
python_version=$(python3 --version 2>&1 | cut -d' ' -f2 | cut -d'.' -f1,2)
required_version="3.11"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    error "Python 3.11+ is required. Found: $python_version"
fi

# Check if Redis is installed
if ! command -v redis-server &> /dev/null; then
    warn "Redis is not installed. Installing Redis..."
    
    if [[ "$OSTYPE" == "darwin"* ]]; then
        # macOS
        if command -v brew &> /dev/null; then
            brew install redis
        else
            error "Please install Homebrew first: https://brew.sh/"
        fi
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        # Linux
        if command -v apt-get &> /dev/null; then
            sudo apt-get update && sudo apt-get install -y redis-server
        elif command -v yum &> /dev/null; then
            sudo yum install -y redis
        else
            error "Please install Redis manually"
        fi
    else
        error "Unsupported operating system. Please install Redis manually."
    fi
fi

# Start Redis if not running
if ! redis-cli ping &> /dev/null; then
    log "Starting Redis..."
    if [[ "$OSTYPE" == "darwin"* ]]; then
        brew services start redis
    else
        sudo systemctl start redis-server
    fi
    sleep 2
fi

# Check Redis connection
if redis-cli ping | grep -q "PONG"; then
    log "✓ Redis is running"
else
    error "Failed to start Redis"
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    log "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
log "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
log "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
log "Installing Python dependencies..."
pip install -r requirements.txt

# Create necessary directories
log "Creating necessary directories..."
mkdir -p logs media staticfiles

# Run database migrations
log "Running database migrations..."
python manage.py migrate

# Create superuser if it doesn't exist
if ! python manage.py shell -c "from django.contrib.auth.models import User; User.objects.filter(is_superuser=True).exists()" 2>/dev/null; then
    log "Creating superuser..."
    echo "from django.contrib.auth.models import User; User.objects.create_superuser('admin', 'admin@example.com', 'admin')" | python manage.py shell
    log "Superuser created: admin/admin"
fi

# Collect static files
log "Collecting static files..."
python manage.py collectstatic --noinput

# Create logs directory
mkdir -p logs

# Start Celery worker in background
log "Starting Celery worker..."
celery -A malaf worker --loglevel=info --concurrency=2 &
CELERY_PID=$!

# Start Celery beat in background
log "Starting Celery beat..."
celery -A malaf beat --loglevel=info &
CELERY_BEAT_PID=$!

# Function to cleanup background processes
cleanup() {
    log "Shutting down..."
    if [ ! -z "$CELERY_PID" ]; then
        kill $CELERY_PID 2>/dev/null || true
    fi
    if [ ! -z "$CELERY_BEAT_PID" ]; then
        kill $CELERY_BEAT_PID 2>/dev/null || true
    fi
    exit 0
}

# Set trap to cleanup on exit
trap cleanup SIGINT SIGTERM

# Wait a moment for services to start
sleep 3

# Test health check
log "Testing health check..."
if curl -f http://localhost:8000/health/ > /dev/null 2>&1; then
    log "✓ Health check passed"
else
    warn "Health check failed (this is normal if the server isn't running yet)"
fi

# Configuration for port locking
PORT=8000
PID_FILE="logs/django_${PORT}.pid"

# Check if server is already running
if [ -f "$PID_FILE" ]; then
    if kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        error "Server is already running on port $PORT (PID: $(cat "$PID_FILE"))"
    else
        log "Removing stale PID file..."
        rm -f "$PID_FILE"
    fi
fi

# Create PID file
echo $$ > "$PID_FILE"

# Cleanup function
cleanup_server() {
    log "Shutting down Django server..."
    rm -f "$PID_FILE"
    # Kill background processes if they exist
    if [ ! -z "$CELERY_PID" ]; then
        kill $CELERY_PID 2>/dev/null || true
    fi
    if [ ! -z "$CELERY_BEAT_PID" ]; then
        kill $CELERY_BEAT_PID 2>/dev/null || true
    fi
    exit 0
}

# Set trap to cleanup on exit (including the new cleanup function)
trap cleanup_server SIGINT SIGTERM

# Start Django development server
log "Starting Django development server..."
log "Application will be available at: http://localhost:8000"
log "Admin interface: http://localhost:8000/admin"
log "Health check: http://localhost:8000/health/"
log "Metrics: http://localhost:8000/health/metrics/"
log ""
log "Press Ctrl+C to stop all services"

# Start Django server
python manage.py runserver 0.0.0.0:8000
