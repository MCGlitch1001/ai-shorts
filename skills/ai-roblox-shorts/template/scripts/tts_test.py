"""Cross-platform test TTS generator (Windows, macOS, Linux).
Produces a 48 kHz mono WAV stand-in voice for pipeline testing.
usage: python scripts/tts_test.py <script.txt> <out.wav>
"""
import os
import platform
import shutil
import subprocess
import sys
import tempfile

if len(sys.argv) < 3:
    sys.exit("usage: python scripts/tts_test.py <script.txt> <out.wav>")

script_path, out_wav = sys.argv[1], sys.argv[2]
text = open(script_path, encoding="utf-8").read().strip()
os.makedirs(os.path.dirname(os.path.abspath(out_wav)), exist_ok=True)
sysname = platform.system()

with tempfile.TemporaryDirectory() as tmp:
    raw = os.path.join(tmp, "raw.wav")
    if sysname == "Darwin" and shutil.which("say"):
        aiff = os.path.join(tmp, "raw.aiff")
        subprocess.run(["say", "-o", aiff, text], check=True)
        raw = aiff
    elif sysname == "Windows":
        ps = f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SetOutputToWaveFile('{raw}'); $s.Speak([IO.File]::ReadAllText('{script_path}')); $s.Dispose()"
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)
    elif shutil.which("espeak-ng"):
        subprocess.run(["espeak-ng", "-s", "175", "-w", raw, text], check=True)
    elif shutil.which("espeak"):
        subprocess.run(["espeak", "-s", "175", "-w", raw, text], check=True)
    else:
        sys.exit("No system TTS found (install espeak-ng on Linux, or use macOS 'say' / Windows SAPI).")

    subprocess.run(["ffmpeg", "-y", "-i", raw, "-ac", "1", "-ar", "48000", out_wav], check=True)

print(f"test TTS -> {out_wav}")
