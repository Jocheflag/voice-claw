# voice-claw

Jarvis-style voice interface for [OpenClaw](https://openclaw.ai). Speak a prompt, hear the response.

## How it works

1. Press **Enter** to start listening
2. Speak your prompt — recording stops automatically when you go silent (VAD)
3. Your speech is transcribed via Google Speech Recognition (free, no API key)
4. The transcription is sent to `openclaw agent` and the response is spoken back via macOS `say`

## Requirements

- macOS (uses the built-in `say` command for TTS)
- Python 3.9+
- `openclaw` CLI in your `PATH`
- A working microphone

## Install dependencies

```bash
pip3 install sounddevice SpeechRecognition numpy
```

Or just run the launcher script which installs them automatically:

```bash
chmod +x start_voice.sh
./start_voice.sh
```

## Run

```bash
python3 voice_claw.py
# or
./start_voice.sh
```

## Tuning

At the top of `voice_claw.py`:

| Constant | Default | Description |
|---|---|---|
| `SILENCE_THRESHOLD` | `600` | RMS level (0–32767) that counts as "speech". Raise if ambient noise triggers false starts. |
| `POST_SPEECH_SILENCE` | `1.5` | Seconds of silence after speech before recording stops. |
| `MAX_RECORD_SECONDS` | `30` | Hard cap — recording stops here even if silence never arrives. |

## Controls

| Action | Effect |
|---|---|
| Enter | Start listening |
| Ctrl+C | Quit |
