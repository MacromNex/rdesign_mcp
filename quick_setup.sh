#!/bin/bash
# Quick setup script for RDesign MCP
# RNA sequence design and analysis tools for protein structure-guided RNA generation

set -e
cd "$(dirname "$0")"

echo "Setting up RDesign MCP..."

# Create conda/mamba environment with Python 3.10
(command -v mamba >/dev/null 2>&1 && mamba create -p ./env python=3.10 -y) || \
(command -v conda >/dev/null 2>&1 && conda create -p ./env python=3.10 -y) || \
(echo "Warning: Neither mamba nor conda found, creating venv instead" && python3 -m venv ./env)

# Install MCP dependencies
./env/bin/pip install --ignore-installed fastmcp

echo "Setup complete for RDesign MCP!"
echo "To activate: conda activate ./env"
