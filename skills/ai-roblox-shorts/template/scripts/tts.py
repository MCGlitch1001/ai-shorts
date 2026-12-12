#!/usr/bin/env python3
"""Unified cross-platform TTS for ai-roblox-shorts (outputs 48 kHz mono WAV).

Supports: edge (free), elevenlabs, openai, qwen3, kokoro, piper, custom (API key + URL), file.
Reads/saves user defaults in ~/.config/ai-shorts/tts.json (or %APPDATA%\\ai-shorts\\tts.json).

Usage:
  .venv/bin/python scripts/tts.py speak <script.txt> <out.wav> [--provider edge] [--voice ID] [--api-key KEY] [--base-url URL]
  .venv/bin/python scripts/tts.py config --provider elevenlabs --api-key KEY --voice ID
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROVIDERS = ("edge", "elevenlabs", "openai", "qwen3", "kokoro", "piper", "custom", "file")


def config_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    primary = base / "ai-shorts" / "tts.json"
    if primary.exists():
        return primary
    legacy = base / "mc-shorts" / "tts.json"
    return legacy if legacy.exists() else primary


def load_config() -> dict[str, Any]:
    p = config_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(updates: dict[str, Any]) -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    p = base / "ai-shorts" / "tts.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    for k, v in updates.items():
        if v is not None:
            cfg[k] = v
    p.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return p


def to_48k_mono(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "48000", str(dst)],
        check=True,
    )


def pace(wav: Path, words: int, wpm: float, tmp: Path) -> None:
    """Change the speed (not the pitch) toward *wpm*, by 15 % at most."""
    import wave

    with wave.open(str(wav), "rb") as w:
        seconds = w.getnframes() / w.getframerate()
    now = words / seconds * 60
    factor = max(0.85, min(1.15, wpm / now))
    if abs(factor - 1) < 0.02:
        return
    out = tmp / "paced.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-af", f"atempo={factor:.4f}", str(out)], check=True)
    shutil.copy(out, wav)
    print(f"paced: {now:.0f} -> {now * factor:.0f} words/min")


def synth_edge(text: str, voice: str, out_raw: Path) -> None:
    try:
        import edge_tts  # type: ignore
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "edge-tts"], check=True)
        import edge_tts  # type: ignore

    async def _run() -> None:
        comm = edge_tts.Communicate(text, voice or "en-US-AndrewMultilingualNeural")
        await comm.save(str(out_raw))

    asyncio.run(_run())


def synth_elevenlabs(text: str, voice: str, api_key: str, model: str, out_raw: Path) -> None:
    key = api_key or os.environ.get("ELEVENLABS_API_KEY", "")
    if not key:
        sys.exit("ElevenLabs requires --api-key or ELEVENLABS_API_KEY.")
    vid = voice or "JBFqnCBsd6RMkjVDRZzb"
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{vid}"
    payload = json.dumps({"text": text, "model_id": model or "eleven_multilingual_v2"}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        out_raw.write_bytes(resp.read())


def synth_openai_or_custom(
    text: str,
    voice: str,
    api_key: str,
    base_url: str,
    model: str,
    out_raw: Path,
) -> None:
    url = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    if not url.endswith("/audio/speech"):
        url = f"{url}/audio/speech"
    key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("TTS_API_KEY", "")
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    payload = json.dumps(
        {
            "model": model or "gpt-4o-mini-tts",
            "input": text,
            "voice": voice or "alloy",
            "response_format": "wav",
        }
    ).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=120) as resp:
        out_raw.write_bytes(resp.read())


def main() -> int:
    parser = argparse.ArgumentParser(description="Unified TTS for ai-roblox-shorts")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("speak", help="Synthesize script.txt to 48 kHz mono WAV")
    sp.add_argument("script", help="Path to script.txt (or audio file for --provider file)")
    sp.add_argument("out", help="Output WAV path")
    sp.add_argument("--provider", choices=PROVIDERS)
    sp.add_argument("--voice")
    sp.add_argument("--model")
    sp.add_argument("--api-key")
    sp.add_argument("--base-url")
    sp.add_argument("--wpm", type=float, help="retention format: nudge the speed toward this pace (165), calm voice")

    cf = sub.add_parser("config", help="Save default TTS settings")
    cf.add_argument("--provider", choices=PROVIDERS)
    cf.add_argument("--voice")
    cf.add_argument("--model")
    cf.add_argument("--api-key")
    cf.add_argument("--base-url")
    cf.add_argument("--show", action="store_true")

    args = parser.parse_args()
    cfg = load_config()

    if args.cmd == "config":
        if args.show:
            safe = {k: ("***" if k == "api_key" and v else v) for k, v in cfg.items()}
            print(json.dumps(safe, indent=2))
            return 0
        p = save_config(
            {
                "provider": args.provider,
                "voice": args.voice,
                "model": args.model,
                "api_key": args.api_key,
                "base_url": args.base_url,
            }
        )
        print(f"Saved TTS config -> {p}")
        return 0

    provider = args.provider or cfg.get("provider") or "edge"
    voice = args.voice or cfg.get("voice") or ""
    model = args.model or cfg.get("model") or ""
    api_key = args.api_key or cfg.get("api_key") or ""
    base_url = args.base_url or cfg.get("base_url") or ""

    if args.wpm and provider == "edge" and not args.voice:
        voice = "en-US-ChristopherNeural"           # calm and flat
    src_path = Path(args.script)
    out_path = Path(args.out)

    if provider == "file":
        to_48k_mono(src_path, out_path)
        print(f"Normalized audio -> {out_path}")
        return 0

    text = src_path.read_text(encoding="utf-8").strip()
    if not text:
        sys.exit(f"Empty script: {src_path}")

    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "raw.audio"
        if provider == "edge":
            raw = Path(tmp) / "raw.mp3"
            synth_edge(text, voice, raw)
        elif provider == "elevenlabs":
            raw = Path(tmp) / "raw.mp3"
            synth_elevenlabs(text, voice, api_key, model, raw)
        elif provider in {"openai", "custom", "qwen3"}:
            synth_openai_or_custom(text, voice, api_key, base_url, model, raw)
        else:
            sys.exit(
                f"Provider '{provider}' requires offline model setup; use edge, elevenlabs, openai, custom, qwen3, or file."
            )
        to_48k_mono(raw, out_path)
        if args.wpm:
            pace(out_path, len(text.split()), args.wpm, Path(tmp))

    print(f"TTS ({provider}) -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
