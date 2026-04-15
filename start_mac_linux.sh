#!/bin/bash

echo ""
echo "  ================================================"
echo "    ClearWave - AI Background Noise Remover"
echo "  ================================================"
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
    echo "  ERROR: python3 not found. Please install Python 3.8+"
    exit 1
fi

# Check ffmpeg
if ! command -v ffmpeg &> /dev/null; then
    echo "  NOTE: ffmpeg not found. Only WAV files will work."
    echo "  Install: brew install ffmpeg  (Mac) or  sudo apt install ffmpeg  (Linux)"
    echo ""
fi

# Install dependencies
echo "  Installing dependencies..."
pip3 install -r requirements.txt -q

# Create folders
mkdir -p uploads outputs

echo ""
echo "  Starting ClearWave at http://localhost:5000"
echo "  Press Ctrl+C to stop."
echo ""

# Open browser
sleep 1 && (open http://localhost:5000 || xdg-open http://localhost:5000) &

python3 app.py
