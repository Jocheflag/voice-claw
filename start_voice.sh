#!/bin/bash
# start_voice.sh - Launch Voice Claw

echo "Checking dependencies..."
pip3 install -q sounddevice SpeechRecognition numpy 2>/dev/null

echo "Starting Voice Claw..."
python3 "$(dirname "$0")/voice_claw.py"
