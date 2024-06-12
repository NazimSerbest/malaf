#!/bin/bash
# Malaf Server Startup Script

echo "Starting Malaf server..."

# Activate virtual environment
source venv/bin/activate

# Run migrations (optional, uncomment if needed)
# python3 manage.py migrate

# Start the development server on port 8002, without autoreload
export DJANGO_SETTINGS_MODULE=malaf.settings
mkdir -p logs
python3 manage.py runserver 0.0.0.0:8002 --noreload | tee logs/django_server_8002.log


