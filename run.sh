#!/bin/bash
# Start script for Edge AI Quantization Explorer

echo "================================================"
echo "  Edge AI Quantization Explorer"
echo "  Starting application..."
echo "================================================"

# Check if virtual environment exists
if [ -d "venv" ]; then
    echo "✓ Virtual environment found"
    source venv/bin/activate
else
    echo "⚠ No virtual environment found. Creating one..."
    python3 -m venv venv
    source venv/bin/activate
    echo "✓ Virtual environment created"
fi

# Check if dependencies are installed
if ! python3 -c "import flask" 2>/dev/null; then
    echo "⚠ Dependencies not installed. Installing..."
    pip install -r requirements.txt
    echo "✓ Dependencies installed"
else
    echo "✓ Dependencies already installed"
fi

# Create necessary directories
mkdir -p models converted_models uploads results reports logs database static/generated

echo ""
echo "✓ All checks passed"
echo ""
echo "Starting Flask application..."
echo "Dashboard will be available at: http://0.0.0.0:5000"
echo ""
echo "Press Ctrl+C to stop the server"
echo "================================================"
echo ""

# Start the application
python3 app.py
