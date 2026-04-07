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
import threading
import sounddevice as sd
import numpy as np
import wave
import speech_recognition as sr

SAMPLE_RATE = 16000
CHANNELS = 1

# VAD tuning: RMS threshold for 16-bit audio (0–32767).
# Raise if mic picks up too much ambient noise; lower if voice isn't detected.
SILENCE_THRESHOLD = 600
# Seconds of silence after speech before recording stops.
POST_SPEECH_SILENCE = 1.5
# Hard cap on recording time even if silence never arrives.
MAX_RECORD_SECONDS = 30


def speak(text):
    """Speak text using macOS say command."""
    # Strip markdown for cleaner speech
    clean = text.replace("**", "").replace("*", "").replace("`", "").replace("#", "")
    print(f"\n[Claw]: {clean[:200]}{'...' if len(clean) > 200 else ''}")
    try:
        subprocess.run(
            ["say", "-r", "180", clean[:500]],
            check=False,
            timeout=60,
        )
    except subprocess.TimeoutExpired:
        print("  [TTS]: say timed out, skipping speech output")


def record_audio():
    """Record with VAD: stops when silence follows speech, or MAX_RECORD_SECONDS reached.

    Returns an sr.AudioData object, or None if nothing was captured.
    """
    chunk = 1024  # frames per callback block
    frames = []
    speech_started = False
    silent_chunks = 0
    required_silence_chunks = int(POST_SPEECH_SILENCE * SAMPLE_RATE / chunk)
    stop_event = threading.Event()

    def callback(indata, frame_count, time_info, status):
        nonlocal speech_started, silent_chunks
        frames.append(indata.copy())
        rms = float(np.sqrt(np.mean(indata.astype(np.float32) ** 2)))
        if rms > SILENCE_THRESHOLD:
            speech_started = True
            silent_chunks = 0
        elif speech_started:
            silent_chunks += 1
            if silent_chunks >= required_silence_chunks:
                stop_event.set()

    print("  Listening... (speak now, auto-stops on silence)", end="", flush=True)
    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=CHANNELS,
        dtype="int16",
        blocksize=chunk,
        callback=callback,
    ):
        stop_event.wait(timeout=MAX_RECORD_SECONDS)
    print(" done.", flush=True)

    if not frames:
        return None

    audio_data = np.concatenate(frames, axis=0)

    # Write to a closed temp file so wave.open() gets exclusive access.
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    tmp.close()
    with wave.open(tmp.name, "wb") as wf:
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(2)  # int16 = 2 bytes
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(audio_data.tobytes())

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
        timeout=90,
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

            # Record with VAD
            audio = record_audio()

            if audio is None:
                speak("No audio captured. Try again.")
                continue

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
