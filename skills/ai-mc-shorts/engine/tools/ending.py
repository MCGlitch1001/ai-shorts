"""The last seconds of a video, once per platform, on top of footage that was recorded and edited once.

edit.py renders the master (<out>.master.mp4): the whole video, with the outro's picture (the player jumping and
punching) but no voice and no captions over it. For each platform this adds, in ONE encode:

  - the platform's outro voice ("Like, subscribe, ..." or "Like, follow, ..."), at the video's own voice loudness
  - its captions, in the video's caption style
  - an overlay if the caller has one (a channel's account handle, burned in for the whole video)
  - a fade to black: picture and sound start fading 0.3 s before the last word ends and take 0.5 s

Used by edit.py (the plain versions) and by a channel's finish step (the same, plus the handle).
Python 3.9+; needs the engine's Python (Pillow) like edit.py.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import outro  # noqa: E402

# colours of the words a viewer is asked to act on; the video's own key word colours still apply to the rest
ACTION_WORDS = ("like", "subscribe", "follow")
PEAK_LIMIT = 0.84     # -1.5 dBFS, where the master peaks: the outro voice on top must not go past it
ADJECTIVE_COLOUR = "y"
ACTION_COLOUR = "r"


def master_path(out: Path) -> Path:
    """short.mp4 -> short.master.mp4"""
    return out.with_name(f"{out.stem}.master{out.suffix}")


def variant_path(out: Path, variant: str) -> Path:
    """The YouTube version is the video's own file (short.mp4); the others sit beside it (short.ig.mp4)."""
    return out if variant == "yt" else out.with_name(f"{out.stem}.{variant}{out.suffix}")


def key_words(variant: str, adjective: str) -> dict[str, str]:
    keys = {w: ACTION_COLOUR for w in ACTION_WORDS}
    for w in adjective.replace("-", " ").split():
        keys[w] = ADJECTIVE_COLOUR
    keys[adjective] = ADJECTIVE_COLOUR
    return keys


def _words(here: Path, variant: str, text: str, tmp: str) -> list[dict]:
    """The word times of one platform's outro voice (from its file, else by listening to it)."""
    import edit
    names = outro.voice_names(variant)
    try:
        words = json.loads((here / names["words"]).read_text(encoding="utf-8"))
        if isinstance(words, list) and words:
            return words
    except (OSError, ValueError):
        pass
    words = edit.whisper_words(here / names["voice"], tmp)
    return edit.fix_spelling(words, text) if words else []


def _body_loudness(master: Path, seconds: float, tmp: str) -> Optional[float]:
    """How loud the video's own voice is in the master, so the outro's voice sits at the same level."""
    wav = Path(tmp) / "body.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", f"{max(1.0, seconds):.3f}", "-i", str(master), "-vn",
                    "-ac", "2", "-ar", "48000", str(wav)], check=True)
    return audio.lufs(wav)


def _level_in_mix(master: Path, voice: Path, at: float, end: float, target: float, tmp: str) -> float:
    """Gain (dB) for the outro voice so that the outro, as it will sound (the master's game sound and music under the
    voice), is as loud as the video's own voice with its. Measured on the outro's few seconds only."""
    window = Path(tmp) / "outro_window.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-t", f"{end - at:.3f}", "-i", str(master), "-vn",
                    "-ac", "2", "-ar", "48000", str(window)], check=True)
    gain = 0.0
    for _ in range(3):
        mixed = Path(tmp) / "outro_mix.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(window), "-i", str(voice), "-filter_complex",
                        f"[1:a]volume={gain:.2f}dB[v];[0:a][v]amix=inputs=2:normalize=0:duration=first[m]", "-map", "[m]",
                        "-ac", "2", "-ar", "48000", str(mixed)], check=True)
        have = audio.lufs(mixed)
        if have is None or abs(target - have) < 0.15:
            break
        gain += target - have
    return gain


def render_variant(here: Path, cfg: dict, variant: str, dst: Path, *, master: Optional[Path] = None,
                   timeline: Optional[dict] = None, overlay: Optional[tuple[Path, int, int]] = None,
                   crf: int = 16, preset: str = "fast", tmp: Optional[str] = None) -> Path:
    """Write one platform's finished video to *dst*. *here*: the project folder (edit.json, voice.wav, outro.json and
    the outro voices); *overlay*: (png, x, y) laid over the whole video, faded out with it."""
    import edit
    here = Path(here)
    own = tmp is None
    tmp = tmp or tempfile.mkdtemp(prefix="ending-")
    try:
        fmt, W, H = edit.resolve_format(cfg)
        L = edit.layout(fmt, W, H)
        master = Path(master) if master else master_path(here / cfg.get("out", "short.mp4"))
        if not master.exists():
            sys.exit(f"no {master.name}: run the edit first (mcs.py edit)")
        problems = outro.folder_issues(here)
        if timeline is None and not problems:
            timeline = outro.folder_timeline(here, edit.dur(here / cfg["voice"]), estimate=False)
        if problems or timeline is None:
            sys.exit("\n".join(problems) or "the outro voices are missing: run mcs.py voice")
        info = outro.load(here)
        text = outro.line(variant, info["adjective"])
        names = outro.voice_names(variant)
        voice_file = here / names["voice"]
        at, end, length = timeline["at"], timeline["end"][variant], timeline["length"][variant]
        fade_at = end - outro.FADE_LEAD

        # the outro's voice at the level of the video's own
        target = _body_loudness(master, at - outro.GAP, tmp)
        target = target if target is not None else audio.VOICE_LUFS
        voice = audio.at_loudness(voice_file, Path(tmp) / "outro_voice.wav", target)
        gain = _level_in_mix(master, voice, at, end, target, tmp)

        # captions, timed on the outro's own words
        words = _words(here, variant, text, tmp)
        style, sheet, keys, ycap, maxw = edit.caption_style(cfg, L, key_words(variant, info["adjective"]))
        caps = edit.caption_overlays(words, length, sheet=sheet, style=style, keys=keys, ycap=ycap, maxw=maxw, L=L,
                                     W=W, H=H, tmp=tmp, offset=at, prefix=f"o{variant}")

        ins = ["-i", str(master), "-i", str(voice)]
        fl, last = [], "0:v"
        for k, (t0, t1, png) in enumerate(caps):
            ins += ["-i", str(png)]
            fl.append(f"[{last}][{k + 2}:v]overlay=x=(W-w)/2:y={ycap}:enable='between(t,{t0:.3f},{t1:.3f})'[c{k}]")
            last = f"c{k}"
        if overlay:
            png, x, y = overlay
            ins += ["-i", str(png)]
            fl.append(f"[{last}][{len(caps) + 2}:v]overlay={x}:{y}:format=auto[h]")
            last = "h"
        fl.append(f"[{last}]fade=t=out:st={fade_at:.3f}:d={outro.FADE}:color=black,format=yuv420p[v]")
        ms = int(round(at * 1000))
        fl.append(f"[1:a]aresample=48000,volume={gain:.2f}dB,adelay={ms}|{ms}[vo]")
        fl.append("[0:a]aresample=48000[ga]")
        fl.append(f"[ga][vo]amix=inputs=2:normalize=0:duration=first,atrim=0:{length:.3f},asetpts=N/SR/TB,"
                  f"alimiter=limit={PEAK_LIMIT}:level=disabled,"
                  f"afade=t=out:st={fade_at:.3f}:d={outro.FADE},aresample=48000[a]")
        dst = Path(dst)
        part = dst.with_name(dst.stem + ".part" + dst.suffix)
        edit.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[v]", "-map", "[a]",
                  "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                  "-t", f"{length:.3f}", "-movflags", "+faststart", str(part)])
        part.replace(dst)
        return dst
    finally:
        if own:
            import shutil
            shutil.rmtree(tmp, ignore_errors=True)


def render_all(here: Path, cfg: dict, timeline: dict, *, master: Path, final: Path, tmp: str) -> dict[str, Path]:
    """Every platform's plain version (no handle): {variant: path}. short.mp4 is the YouTube one."""
    made = {}
    for variant in outro.VARIANTS:
        made[variant] = render_variant(here, cfg, variant, variant_path(final, variant), master=master,
                                       timeline=timeline, tmp=tmp)
    return made


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Render one platform's version of a project's ending from its master.")
    ap.add_argument("project", help="the project folder (with edit.json and the master video)")
    ap.add_argument("variant", choices=outro.VARIANTS)
    ap.add_argument("--out", help="where to write it (default: next to the video, e.g. short.ig.mp4)")
    a = ap.parse_args(argv)
    here = Path(a.project).resolve()
    cfg = json.loads((here / "edit.json").read_text(encoding="utf-8"))
    final = here / cfg.get("out", "short.mp4")
    dst = Path(a.out) if a.out else variant_path(final, a.variant)
    print(render_variant(here, cfg, a.variant, dst))
    return 0


if __name__ == "__main__":
    import _pyenv
    _pyenv.reexec()
    sys.exit(main())
