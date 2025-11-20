#!/bin/bash
# Malaf Server Startup Script

echo "Starting Malaf server..."

# Configuration
PORT=8002
PID_FILE="logs/django_${PORT}.pid"

# Check if server is already running
if [ -f "$PID_FILE" ]; then
    if kill -0 $(cat "$PID_FILE") 2>/dev/null; then
        echo "ERROR: Server is already running on port $PORT (PID: $(cat "$PID_FILE"))"
        echo "Use 'kill $(cat "$PID_FILE")' to stop the existing server first."
        exit 1
    else
        echo "Removing stale PID file..."
        rm -f "$PID_FILE"
    fi
fi

# Create PID file
echo $$ > "$PID_FILE"
echo "Server starting on port $PORT..."

# Cleanup function
cleanup() {
    echo "Shutting down server..."
    rm -f "$PID_FILE"
    exit 0
}

# Set trap for cleanup
trap cleanup SIGINT SIGTERM

# Activate virtual environment
source venv/bin/activate

# Run migrations (optional, uncomment if needed)
# python3 manage.py migrate

# Start the development server on port 8002, without autoreload
export DJANGO_SETTINGS_MODULE=malaf.settings
mkdir -p logs
python3 manage.py runserver 0.0.0.0:8002 --noreload | tee logs/django_server_8002.log


