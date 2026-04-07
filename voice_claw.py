#!/usr/bin/env python3
"""
voice_claw.py - Jarvis-style voice interface for OpenClaw
Uses macOS 'say' for TTS and Google Speech Recognition for STT
"""

import sys
import time
import subprocess
import json
import tempfile
import os
import sounddevice as sd
import numpy as np
import wave
import speech_recognition as sr

SAMPLE_RATE = 16000
CHANNELS = 1


def speak(text):
    """Speak text using macOS say command."""
    # Strip markdown for cleaner speech
    clean = text.replace("**", "").replace("*", "").replace("`", "").replace("#", "")
    print(f"\n[Claw]: {clean[:200]}{'...' if len(clean) > 200 else ''}")
    subprocess.run(["say", "-r", "180", clean[:500]], check=False)


def record_audio(duration=6):
    """Record audio for given seconds, return AudioData."""
    print(f"  Recording for {duration}s...", end="", flush=True)
    audio_data = sd.rec(
        int(duration * SAMPLE_RATE),
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="int16"
    )
    sd.wait()
    print(" done.", flush=True)

    # Save to temp WAV
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    with wave.open(tmp.name, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)  # int16 = 2 bytes
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_data.tobytes())

    # Load into SpeechRecognition AudioData
    r = sr.Recognizer()
    with sr.AudioFile(tmp.name) as source:
        audio = r.record(source)
    os.unlink(tmp.name)
    return audio


def transcribe(audio):
    """Transcribe audio using Google Speech Recognition (free, no key needed)."""
    r = sr.Recognizer()
    try:
        text = r.recognize_google(audio)
        return text
    except sr.UnknownValueError:
        return None
    except sr.RequestError as e:
        print(f"  [STT Error]: {e}")
        return None


SESSION_KEY = "voice-claw"


def send_to_claw(text):
    """Send message to OpenClaw agent and return response."""
    result = subprocess.run(
        ["openclaw", "agent", "--json", "--session-id", SESSION_KEY, "-m", text],
        capture_output=True,
        text=True,
        timeout=90
    )
    if result.returncode != 0:
        print(f"  [Agent Error]: {result.stderr[:100]}")
        return None

    output = result.stdout.strip()
    if not output:
        return None

    try:
        data = json.loads(output)
        # Navigate: result.payloads[0].text
        result_obj = data.get("result", data)
        payloads = result_obj.get("payloads", [])
        if payloads and isinstance(payloads[0].get("text"), str):
            return payloads[0]["text"]
        # Fallbacks
        for field in ["reply", "text", "content", "message"]:
            if isinstance(result_obj.get(field), str):
                return result_obj[field]
        return None
    except (json.JSONDecodeError, AttributeError):
        return output[:500] if output else None


def main():
    print("=== Voice Claw ===")
    print("Jarvis-style voice interface for OpenClaw")
    print("Press Enter to speak, Ctrl+C to exit\n")

    speak("Voice Claw ready. Press Enter to speak.")

    while True:
        try:
            print("\nPress Enter to speak...", end="", flush=True)
            input()

            # Record
            audio = record_audio(duration=6)

            # Transcribe
            print("  Transcribing...", flush=True)
            user_text = transcribe(audio)

            if not user_text:
                speak("I didn't catch that. Try again.")
                continue

            print(f"\n[You]: {user_text}")

            # Send to Claw
            print("  Thinking...", flush=True)
            response = send_to_claw(user_text)

            if not response:
                speak("I couldn't get a response. Try again.")
                continue

            # Speak response
            speak(response)

        except KeyboardInterrupt:
            print("\n\nLater!")
            speak("Later!")
            sys.exit(0)
        except Exception as e:
            print(f"  [Error]: {e}")
            time.sleep(1)


if __name__ == "__main__":
    main()
