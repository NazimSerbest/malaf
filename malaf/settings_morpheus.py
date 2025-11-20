"""
Django settings for malaf project with Morpheus integration.

This extends the main settings to include Morpheus morphological analysis engine configuration.
"""

from .settings import *

# Morpheus Configuration
# Path to the Morpheus installation directory
MORPHEUS_PATH = '/opt/morpheus'

# Alternative paths to try if the default doesn't exist
MORPHEUS_ALTERNATIVE_PATHS = [
    '/usr/local/morpheus',
    '/usr/morpheus',
    os.path.join(BASE_DIR, 'morpheus'),
    os.path.join(BASE_DIR, 'external', 'morpheus'),
]

# Try to find Morpheus installation
import os
if not os.path.exists(MORPHEUS_PATH):
    for alt_path in MORPHEUS_ALTERNATIVE_PATHS:
        if os.path.exists(alt_path):
            MORPHEUS_PATH = alt_path
            break

# Morpheus binary and library paths
MORPHEUS_BIN = os.path.join(MORPHEUS_PATH, 'bin', 'cruncher')
MORPHEUS_LIB = os.path.join(MORPHEUS_PATH, 'stemlib')

# Morpheus timeout settings (in seconds)
MORPHEUS_TIMEOUT = 30
MORPHEUS_MAX_FORMS = 1000  # Maximum number of forms to return

# Enable/disable Morpheus features
MORPHEUS_ENABLED = True
MORPHEUS_GREEK_ENABLED = True
MORPHEUS_LATIN_ENABLED = True

# Disambiguation settings
MORPHEUS_DISAMBIGUATION_ENABLED = True
MORPHEUS_SHOW_MORPHOLOGY = True  # Show detailed morphological analysis

# Logging configuration for Morpheus
LOGGING['loggers']['morpheus'] = {
    'handlers': ['file', 'console'],
    'level': 'INFO',
    'propagate': False,
}

# Add Morpheus service to installed apps if not already present
if 'core.services.morpheus_service' not in INSTALLED_APPS:
    INSTALLED_APPS.append('core.services.morpheus_service')

