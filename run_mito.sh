#!/bin/bash
echo "=== Starting Sumi Companion Backend Server ==="
CD_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$CD_DIR"

export MITO_HEADLESS=1
# Let Sumi.app's native AVAudioEngine + SFSpeechRecognizer own the Mac mic/speaker
# so Python never fights it for audio devices or fails silently on PyAudio.
export MITO_NO_LOCAL_LIVE="${MITO_NO_LOCAL_LIVE:-1}"
export PYTHONUNBUFFERED=1

if [ -x "/Library/Frameworks/Python.framework/Versions/3.10/bin/python3" ]; then
    PYTHON_BIN="/Library/Frameworks/Python.framework/Versions/3.10/bin/python3"
elif [ -f "$CD_DIR/.venv/bin/python3" ]; then
    PYTHON_BIN="$CD_DIR/.venv/bin/python3"
else
    PYTHON_BIN="python3"
fi

echo "Using Python: $PYTHON_BIN"
exec "$PYTHON_BIN" Main.py
