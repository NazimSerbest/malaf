#!/bin/bash

# Setup script for Morpheus morphological analysis engine
# This script downloads, compiles, and installs Morpheus for use with the Malaf project

set -e

echo "Setting up Morpheus morphological analysis engine..."

# Configuration
MORPHEUS_VERSION="1.0.4"
MORPHEUS_URL="https://github.com/perseids-tools/morpheus/archive/refs/tags/v${MORPHEUS_VERSION}.tar.gz"
INSTALL_DIR="/opt/morpheus"
TEMP_DIR="/tmp/morpheus_setup"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
if [[ $EUID -eq 0 ]]; then
    print_warning "This script is running as root. This is not recommended for security reasons."
    read -p "Do you want to continue? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check system requirements
print_status "Checking system requirements..."

# Check for required tools
for tool in wget curl make gcc flex; do
    if ! command -v $tool &> /dev/null; then
        print_error "$tool is required but not installed. Please install it first."
        exit 1
    fi
done

print_status "All required tools are available."

# Create temporary directory
print_status "Creating temporary directory..."
rm -rf $TEMP_DIR
mkdir -p $TEMP_DIR
cd $TEMP_DIR

# Download Morpheus
print_status "Downloading Morpheus v${MORPHEUS_VERSION}..."
if [ -f "morpheus-${MORPHEUS_VERSION}.tar.gz" ]; then
    print_status "Morpheus archive already exists, skipping download."
else
    wget -O "morpheus-${MORPHEUS_VERSION}.tar.gz" "$MORPHEUS_URL"
fi

# Extract archive
print_status "Extracting Morpheus..."
tar -xzf "morpheus-${MORPHEUS_VERSION}.tar.gz"
cd "morpheus-${MORPHEUS_VERSION}"

# Create installation directory
print_status "Creating installation directory..."
sudo mkdir -p $INSTALL_DIR

# Build Morpheus
print_status "Building Morpheus..."

# Check OS and set appropriate flags
if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS
    print_status "Detected macOS, using macOS build flags..."
    cd src/
    make clean
    CFLAGS='-std=gnu89 -Wno-return-type -Wno-implicit-function-declaration' make LOADLIBES='-ll'
    make install PREFIX=$INSTALL_DIR
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    # Linux
    print_status "Detected Linux, using Linux build flags..."
    cd src/
    make clean
    CFLAGS='-std=gnu89 -fcommon' make
    make install PREFIX=$INSTALL_DIR
else
    print_error "Unsupported operating system: $OSTYPE"
    exit 1
fi

# Build stemlibs
print_status "Building stemlibs..."

# Greek stemlib
print_status "Building Greek stemlib..."
cd ../stemlib/Greek/
make clean
PATH="$PATH:$INSTALL_DIR/bin" MORPHLIB='..' make
PATH="$PATH:$INSTALL_DIR/bin" MORPHLIB='..' make

# Latin stemlib
print_status "Building Latin stemlib..."
cd ../Latin/
make clean
PATH="$PATH:$INSTALL_DIR/bin" MORPHLIB='..' make
PATH="$PATH:$INSTALL_DIR/bin" MORPHLIB='..' make

# Copy stemlibs to installation directory
print_status "Installing stemlibs..."
sudo cp -r ../Greek $INSTALL_DIR/stemlib/
sudo cp -r ../Latin $INSTALL_DIR/stemlib/

# Set permissions
print_status "Setting permissions..."
sudo chown -R root:root $INSTALL_DIR
sudo chmod -R 755 $INSTALL_DIR

# Test installation
print_status "Testing Morpheus installation..."
if [ -f "$INSTALL_DIR/bin/cruncher" ]; then
    print_status "Morpheus binary found at $INSTALL_DIR/bin/cruncher"
else
    print_error "Morpheus binary not found after installation!"
    exit 1
fi

# Test with a simple example
print_status "Testing Morpheus with a simple Greek word..."
export MORPHLIB="$INSTALL_DIR/stemlib"
if echo "λόγος" | $INSTALL_DIR/bin/cruncher -S -n 2>/dev/null | grep -q "λόγος"; then
    print_status "Morpheus test successful!"
else
    print_warning "Morpheus test failed, but installation may still work."
fi

# Create configuration file for Django
print_status "Creating Django configuration..."
cat > /tmp/morpheus_settings.py << EOF
# Morpheus Configuration for Malaf
# Add these settings to your Django settings.py file

# Morpheus paths
MORPHEUS_PATH = '$INSTALL_DIR'
MORPHEUS_BIN = '$INSTALL_DIR/bin/cruncher'
MORPHEUS_LIB = '$INSTALL_DIR/stemlib'

# Enable Morpheus features
MORPHEUS_ENABLED = True
MORPHEUS_GREEK_ENABLED = True
MORPHEUS_LATIN_ENABLED = True
MORPHEUS_DISAMBIGUATION_ENABLED = True

# Timeout settings
MORPHEUS_TIMEOUT = 30
MORPHEUS_MAX_FORMS = 1000
EOF

print_status "Configuration file created at /tmp/morpheus_settings.py"
print_status "Please add the contents of this file to your Django settings.py"

# Clean up
print_status "Cleaning up temporary files..."
cd /
rm -rf $TEMP_DIR

print_status "Morpheus installation completed successfully!"
print_status "Installation directory: $INSTALL_DIR"
print_status "Binary location: $INSTALL_DIR/bin/cruncher"
print_status "Stemlib location: $INSTALL_DIR/stemlib"

echo
print_status "Next steps:"
echo "1. Add the configuration from /tmp/morpheus_settings.py to your Django settings.py"
echo "2. Restart your Django application"
echo "3. Test the tokenize functionality in the admin interface"

echo
print_status "To test Morpheus manually:"
echo "export MORPHLIB='$INSTALL_DIR/stemlib'"
echo "echo 'λόγος' | $INSTALL_DIR/bin/cruncher -S -n"
echo "echo 'cactus' | $INSTALL_DIR/bin/cruncher -L -S -n"

