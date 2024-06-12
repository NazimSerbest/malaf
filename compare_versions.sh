#!/bin/bash

echo "=== Malaf Version Comparison ==="
echo "Original: /Users/nazim/Malaf"
echo "Modularized: /Users/nazim/malaf_0.1"

# Compare file sizes
echo -e "\n=== File Size Comparison ==="
echo "Original admin.py: $(wc -l < /Users/nazim/Malaf/core/admin.py) lines"
echo "Modularized admin files:"
find /Users/nazim/malaf_0.1/core/admin -name "*.py" -exec wc -l {} + | tail -1

# Compare functionality
echo -e "\n=== Functionality Test ==="
cd /Users/nazim/malaf_0.1
python manage.py check

echo -e "\n=== Directory Structure Comparison ==="
echo "Original structure:"
ls -la /Users/nazim/Malaf/core/ | head -10

echo -e "\nModularized structure:"
ls -la /Users/nazim/malaf_0.1/core/admin/ | head -10

echo -e "\n=== Management Commands Organization ==="
echo "Original commands:"
ls /Users/nazim/Malaf/core/management/commands/ | grep -v __pycache__

echo -e "\nModularized commands:"
find /Users/nazim/malaf_0.1/core/management/commands/ -name "*.py" | head -10

echo -e "\n=== Both versions ready for testing ==="
echo "To test the original version:"
echo "  cd /Users/nazim/Malaf && python manage.py runserver"
echo ""
echo "To test the modularized version:"
echo "  cd /Users/nazim/malaf_0.1 && python manage.py runserver"
