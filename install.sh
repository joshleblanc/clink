#!/bin/bash
#
# Clink installer
# Installs clink and clink.py to ~/.local/bin and ensures it's in PATH
#

set -e

INSTALL_DIR="${CLINK_INSTALL_DIR:-$HOME/.local/bin}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing Clink..."

# Create install directory if needed
mkdir -p "$INSTALL_DIR"

# Copy clink shell script and clink.py
cp "$SCRIPT_DIR/clink" "$INSTALL_DIR/clink"
cp "$SCRIPT_DIR/clink.py" "$INSTALL_DIR/clink.py"
chmod +x "$INSTALL_DIR/clink"

echo "Installed clink to $INSTALL_DIR/"

# Check if install dir is in PATH
if [[ ":$PATH:" != *":$INSTALL_DIR:"* ]]; then
    echo ""
    echo "Note: $INSTALL_DIR is not in your PATH."
    echo ""

    # Detect shell config file
    SHELL_NAME="$(basename "$SHELL")"
    case "$SHELL_NAME" in
        zsh)
            RC_FILE="$HOME/.zshrc"
            ;;
        bash)
            if [[ -f "$HOME/.bash_profile" ]]; then
                RC_FILE="$HOME/.bash_profile"
            else
                RC_FILE="$HOME/.bashrc"
            fi
            ;;
        *)
            RC_FILE="$HOME/.profile"
            ;;
    esac

    read -p "Add $INSTALL_DIR to PATH in $RC_FILE? [y/N] " -n 1 -r
    echo ""

    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "" >> "$RC_FILE"
        echo "# Added by Clink installer" >> "$RC_FILE"
        echo "export PATH=\"\$PATH:$INSTALL_DIR\"" >> "$RC_FILE"
        echo "Added to $RC_FILE"
        echo "Run 'source $RC_FILE' or start a new shell to use clink."
    else
        echo "To add manually, run:"
        echo "  echo 'export PATH=\"\$PATH:$INSTALL_DIR\"' >> $RC_FILE"
    fi
else
    echo "clink is ready to use!"
fi

# Verify installation
if command -v clink &> /dev/null || [[ -x "$INSTALL_DIR/clink" ]]; then
    echo ""
    echo "Verify installation:"
    "$INSTALL_DIR/clink" --version
fi
