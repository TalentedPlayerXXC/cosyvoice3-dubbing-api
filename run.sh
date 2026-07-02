#!/bin/bash
# CosyVoice3 Dubbing API — startup script
# Usage: ./run.sh [--background]

cd "$(dirname "$0")"
source cosyvoice3-venv/bin/activate

if [ "$1" = "--background" ]; then
    nohup env -u PYTHONPATH python3 -m app.main > server.log 2>&1 &
    echo "Server started in background (PID $!). Log: server.log"
else
    exec env -u PYTHONPATH no_proxy=127.0.0.1,localhost python3 -m app.main
fi
