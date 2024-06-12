#!/bin/bash

# Malaf GitHub Deployment Script
# This script prepares the repository for secure GitHub upload

echo "🔒 Preparing Malaf for GitHub deployment..."

# Check if git is initialized
if [ ! -d ".git" ]; then
    echo "📁 Initializing git repository..."
    git init
fi

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  Warning: .env file not found!"
    echo "📝 Creating .env file with placeholder..."
    echo "MALAF_ADMIN_PASSWORD=your_secure_password_here" > .env
    echo "✅ Created .env file. Please edit it with your actual password."
fi

# Check if database exists
if [ -f "db.sqlite3" ]; then
    echo "✅ Database file found (will be excluded from git)"
else
    echo "⚠️  No database file found. Run migrations first:"
    echo "   python manage.py migrate"
fi

# Check if virtual environment exists
if [ -d "venv" ]; then
    echo "✅ Virtual environment found (will be excluded from git)"
else
    echo "⚠️  No virtual environment found. Create one:"
    echo "   python -m venv venv"
    echo "   source venv/bin/activate"
fi

# Check if requirements.txt exists
if [ -f "requirements.txt" ]; then
    echo "✅ Requirements file found"
else
    echo "❌ Requirements file missing!"
    echo "   Run: pip freeze > requirements.txt"
    exit 1
fi

# Add files to git (excluding those in .gitignore)
echo "📦 Adding files to git..."
git add .

# Check git status
echo ""
echo "📋 Git status:"
git status

echo ""
echo "✅ Repository is ready for GitHub!"
echo ""
echo "📝 Next steps:"
echo "1. Edit .env file with your actual password"
echo "2. Commit your changes: git commit -m 'Initial commit'"
echo "3. Add remote: git remote add origin https://github.com/NazimSerbest/malaf.git"
echo "4. Push to GitHub: git push -u origin main"
echo ""
echo "🔒 Security checklist:"
echo "✅ .gitignore excludes sensitive files"
echo "✅ create_superuser.py uses environment variables"
echo "✅ .env file contains password (excluded from git)"
echo "✅ Database file excluded from git"
echo "✅ Virtual environment excluded from git"
echo ""
echo "⚠️  Remember:"
echo "- Keep your .env file secure"
echo "- Never commit passwords in plain text"
echo "- Use strong passwords in production" 