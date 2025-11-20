#!/bin/bash
set -e

echo "Starting Django application..."

# Conditionally run migrations (skip if SKIP_MIGRATIONS is set)
if [ "$SKIP_MIGRATIONS" != "true" ]; then
    echo "Running migrations..."
    python manage.py migrate
else
    echo "Skipping migrations as requested..."
fi

# Collect static files (always do this to ensure they're up to date)
echo "Collecting static files..."
python manage.py collectstatic --noinput

# Optionally create superuser if requested
if [ "$CREATE_SUPERUSER" = "true" ]; then
    echo "Creating superuser..."
    python manage.py createsuperuser --username admin --email admin@example.com --noinput || echo "Superuser creation failed (may already exist)"
    python manage.py shell -c "from django.contrib.auth.models import User; u = User.objects.filter(username='admin').first(); u.set_password('admin123'); u.save()" 2>/dev/null || echo "Password setting failed"
fi

# Execute the main command
exec "$@"
