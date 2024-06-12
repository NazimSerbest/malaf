.PHONY: start install migrate createsuperuser

# Default port (can be overridden)
PORT ?= 8000

# Start the development server
start:
	@echo "Starting Malaf server on port $(PORT)..."
	@venv/bin/python3 manage.py runserver 127.0.0.1:$(PORT)

# Install dependencies
install:
	@echo "Installing dependencies..."
	@venv/bin/python3 -m pip install -r requirements.txt

# Run database migrations
migrate:
	@echo "Running database migrations..."
	@venv/bin/python3 manage.py migrate

# Create superuser
createsuperuser:
	@echo "Creating superuser..."
	@venv/bin/python3 create_superuser.py

# Start on default port (8000)
start-default:
	@echo "Starting Malaf server on default port 8000..."
	@venv/bin/python3 manage.py runserver 127.0.0.1:8000

# Setup everything (install, migrate, start)
setup: install migrate start
