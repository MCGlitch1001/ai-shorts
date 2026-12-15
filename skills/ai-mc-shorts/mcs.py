#!/usr/bin/env python3
"""mcs.py: one command to drive a Minecraft video project, step by step. Standard library only, Python 3.9+.

Made so ANY AI agent (big or small) can follow it: after every step, run `next` and do exactly what it prints.

  python3 mcs.py new <name> [--format short|wide] [--dir PATH]   make a project folder (default ./<name>/)
  python3 mcs.py next [<project>]                     the step you're on: what to read, what to do, exact commands
  python3 mcs.py template plan <scene> [--length T] [--write]   a valid starting scene plan (prints, or writes it)
  python3 mcs.py template edit [--write]              a starting edit.json: one shot per script line
  python3 mcs.py doctor                               check the machine (Java, ffmpeg, TTS, ...)
  python3 mcs.py setup [--headless] [--tts PROVIDER]  install what's missing and save skill config
  python3 mcs.py config [--show|--headless|--tts ...] view or update skill settings (headless, voice, ...)
  python3 mcs.py script [<project>]                   check script.txt (pace, hook, hedging) and outro.json
  python3 mcs.py voice [<project>] [tts.py flags]     script.txt -> voice.wav + words.json + lines.json
  python3 mcs.py check [<project>]                    validate plans/*.json offline (milliseconds)
  python3 mcs.py preview [<project>] [scene ...]      record if needed + quick preview contact sheets; game stays open
  python3 mcs.py film [<project>] [scene ...]         the real export of every scene (records first when needed)
  python3 mcs.py edit [<project>] [--check]           edit.json -> the finished video
  python3 mcs.py qa [<project>]                       the sanity checks again on the scenes and the video
  python3 mcs.py stop                                 close the game
  python3 mcs.py update [--check]                     get the newest version of this skill from git

Retention Shorts (the default for new vertical projects; --no-retention for the older style):
  python3 mcs.py new <name> [--archetype exploit_compact|update_news|two_in_one_hack|iterative_discovery]
                            [--catalyst edition_reveal|deliberate_omission|understated_claim]
  python3 mcs.py template script                      the 6-beat writing brief for the project's archetype
  python3 mcs.py script [<project>]                   lint; mechanical fixes are applied to script.txt
  python3 mcs.py storyboard [<project>] [--check] [--force]    script -> storyboard.json, or validate it
  python3 mcs.py publish [<project>] [--force]        publish_pack.json/.md (teases Act 1 only)
  python3 mcs.py audit [<project>]                    post-render QA audit of the video
  python3 mcs.py dryrun [--out DIR]                   storyboard + publish pack for all 4 archetypes, no game

<project> defaults to the current folder when it holds a project.json. On Windows type `python` instead of `python3`.
Every command prints what it did and what to run next. Nothing here needs anything but Python.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent
ENGINE = ROOT / "engine"
TOOLS = ENGINE / "tools"
REFS = ROOT / "references"
sys.path.insert(0, str(TOOLS))
import progress  # noqa: E402  (all four are standard library only)
import leftout  # noqa: E402
import ending  # noqa: E402
import outro  # noqa: E402
import publish  # noqa: E402
import retention  # noqa: E402
import storyboard  # noqa: E402
WIN = os.name == "nt"
PY = "python" if WIN else "python3"

FORMATS = {   # mirrors engine/tools/formats.py (kept here so this script never needs the engine to start)
    "short": {"width": 1080, "height": 1920, "aspect": "9:16", "wps": 4.0, "seconds": "30-70 s", "out": "short.mp4",
              "cut": "every 1.5-2 s"},
    "wide": {"width": 1920, "height": 1080, "aspect": "16:9", "wps": 2.8, "seconds": "3-15 min", "out": "video.mp4",
             "cut": "every 2.5-5 s"},
}
STEPS = ["topic", "facts", "script", "voice", "shots", "plans", "film", "edit", "review"]


# ------------------------------------------------------------------ small helpers
def q(p: Any) -> str:
    """Quote a path or word for the user's shell, so copied commands work with spaces in folder names."""
    s = str(p)
    if WIN:
        return f'"{s}"' if (" " in s or not s) else s
    return shlex.quote(s)


def cmd_line(*parts: Any) -> str:
    return " ".join([PY] + [q(p) for p in parts])


def me(*args: Any) -> str:
    """A command line that runs this script."""
    return cmd_line(ROOT / "mcs.py", *args)


def norm_format(name: Optional[str]) -> str:
    key = (name or "short").strip().lower()
    aliases = {"shorts": "short", "vertical": "short", "9:16": "short", "long": "wide", "longform": "wide",
               "long-form": "wide", "horizontal": "wide", "16:9": "wide"}
    key = aliases.get(key, key)
    if key not in FORMATS:
        raise SystemExit(f"unknown format {name!r}: use short (9:16 Shorts) or wide (16:9 long-form)")
    return key


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return s or "project"


def text_of(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return ""


def filled(p: Path, min_chars: int = 20) -> bool:
    return len(text_of(p)) >= min_chars


def mtime(p: Path) -> float:
    try:
        return p.stat().st_mtime
    except OSError:
        return 0.0


CONFIG_PATH = ROOT / "config.json"


def load_skill_config() -> dict[str, Any]:
    """Read skill-local config.json if present, else {}."""
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_skill_config(updates: dict[str, Any]) -> Path:
    """Merge updates into skill-local config.json without storing secrets."""
    cfg = load_skill_config()
    for k, v in updates.items():
        if k == "tts" and isinstance(v, dict):
            tts_cfg = dict(cfg.get("tts") or {})
            for tk, tv in v.items():
                if tv is None:
                    tts_cfg.pop(tk, None)
                else:
                    tts_cfg[tk] = tv
            cfg["tts"] = tts_cfg
        elif v is None:
            cfg.pop(k, None)
        else:
            cfg[k] = v
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    return CONFIG_PATH


def is_headless(flag: bool = False) -> bool:
    """Return True if headless mode is requested via CLI, SCENE_HEADLESS, or config.json."""
    if flag:
        return True
    env = os.environ.get("SCENE_HEADLESS", "").strip().lower()
    if env in ("1", "true", "yes", "on"):
        return True
    return bool(load_skill_config().get("headless", False))


def run_tool(args: list[Any], capture: bool = False) -> subprocess.CompletedProcess:
    full = [sys.executable] + [str(a) for a in args]
    if capture:
        return subprocess.run(full, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return subprocess.run(full)


def render(p: "Project", title: str, runs: list[list[Any]], verbose: bool = False, scenes: int = 0) -> int:
    """Run render tools with a two-line display (progress, then warnings/errors); full output goes to <title>.log."""
    if verbose:
        rc = 0
        for args in runs:
            rc |= run_tool(args).returncode
        return rc
    with progress.Display(title, p.f(f"{title}.log"), scenes=scenes) as d:
        for i, args in enumerate(runs):
            d.run([sys.executable, *args], span=(i / len(runs), (i + 1) / len(runs)))
    return d.rc


# ------------------------------------------------------------------ the project folder
class Project:
    def __init__(self, folder: Path):
        self.dir = folder.resolve()
        self.meta = json.loads(text_of(self.dir / "project.json") or "{}")
        self.format = norm_format(self.meta.get("format"))
        self.fmt = FORMATS[self.format]
        self.name = self.meta.get("name") or self.dir.name
        self.retention = bool(self.meta.get("retention")) and self.format == "short"
        self.outro = bool(self.meta.get("outro"))   # off only for projects made before the outro existed

    def brand(self) -> dict:
        keys = ("archetype", "comment_catalyst")
        return retention.load_config(CONFIG_PATH, {k: self.meta.get(k) for k in keys})

    def storyboard(self) -> Optional[dict]:
        try:
            return json.loads(self.f("storyboard.json").read_text(encoding="utf-8"))
        except Exception:
            return None

    # files
    def f(self, name: str) -> Path:
        return self.dir / name

    @property
    def scenes(self) -> Path:
        return self.dir / "scenes"

    def plan_files(self) -> list[Path]:
        return sorted((self.dir / "plans").glob("*.json")) if (self.dir / "plans").is_dir() else []

    def plans(self) -> list[tuple[Path, str, dict]]:
        out = []
        for p in self.plan_files():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                d = {}
            name = d.get("name") if isinstance(d, dict) else None
            out.append((p, str(name or p.stem), d if isinstance(d, dict) else {}))
        return out

    def edit_cfg(self) -> dict:
        try:
            return json.loads(self.f("edit.json").read_text(encoding="utf-8"))
        except Exception:
            return {}

    def video(self) -> Path:
        return self.dir / (self.edit_cfg().get("out") or self.meta.get("out") or self.fmt["out"])

    def lines(self) -> list[dict]:
        try:
            return json.loads(self.f("lines.json").read_text(encoding="utf-8"))
        except Exception:
            return []


def find_project(arg: Optional[str]) -> Project:
    folder = Path(arg).expanduser() if arg else Path.cwd()
    if (folder / "project.json").is_file():
        return Project(folder)
    if arg and not folder.exists():
        raise SystemExit(f"no project folder {folder}. Make one first: {me('new', folder.name)}")
    raise SystemExit(
        f"{folder.resolve()} is not an ai-mc-shorts project (no project.json).\n"
        f"Make one with: {me('new', '<short-topic-name>')}   (add --format wide for a 16:9 long-form video)\n"
        f"or pass the project folder: {me('next', '<project folder>')}"
    )


def default_parent() -> Path:
    """Where `new` puts projects: configured projects_dir, <cwd>/mc-pipeline, or ~/mc-pipeline."""
    cfg_dir = load_skill_config().get("projects_dir")
    if isinstance(cfg_dir, str) and cfg_dir.strip():
        return Path(cfg_dir).expanduser().resolve()
    cwd = Path.cwd().resolve()
    try:
        cwd.relative_to(ROOT)
    except ValueError:
        return cwd if cwd.name == "mc-pipeline" else cwd / "mc-pipeline"
    parent = ROOT.parent
    if parent.name == "skills":
        grandparent = parent.parent
        # If installed in <project>/skills/ai-mc-shorts, use <project>/mc-pipeline
        if grandparent != Path.home() and grandparent.name not in {".claude", ".codex", ".gemini", ".cursor", "antigravity", "opencode", "windsurf"}:
            return grandparent / "mc-pipeline"
        return Path.home() / "mc-pipeline"
    return parent / "mc-pipeline"


# ------------------------------------------------------------------ new
STEPS_MD = """# {name}

A Minecraft {label} made with ai-mc-shorts. Format: **{format}** ({width}x{height}, {aspect}).

Do the steps in order. After each one run:

    {next_cmd}

It checks this folder and prints exactly what to do next.

| # | Step | You make | Read first |
|---|---|---|---|
| 1 | Topic | `1-topic.md` | `references/topics.md` |
| 2 | Facts | `2-facts.md` | `references/script.md` Part 1 |
| 3 | Script | `script.txt` | `references/script.md` Parts 2-3 |
| 4 | Voice | `voice.wav`, `words.json`, `lines.json` | `references/tts.md` |
| 5 | Shot plan | `5-shots.md` | `references/shots.md` |
| 6 | Scene plans | `plans/*.json` | `references/plans.md` |
| 7 | Film | `scenes/<scene>/*.mp4` | `references/plans.md` (Recording) |
| 8 | Edit | `edit.json`, `{out}` | `references/edit.md` |
| 9 | Review | `9-upload.md` | `references/review.md` |
"""


def cmd_new(a: argparse.Namespace) -> int:
    fmt = norm_format(a.format)
    parent = Path(a.dir).expanduser().resolve() if a.dir else default_parent()
    folder = parent / slug(a.name)
    if (folder / "project.json").exists() and not a.force:
        print(f"project already exists: {folder}")
        print(f"next: {me('next', folder)}")
        return 0
    (folder / "plans").mkdir(parents=True, exist_ok=True)
    info = FORMATS[fmt]
    meta = {"name": a.name, "slug": slug(a.name), "format": fmt, "out": info["out"],
            "created": _dt.date.today().isoformat(), "skill": str(ROOT), "outro": True}
    if fmt == "short" and not a.no_retention:
        saved = retention.load_config(CONFIG_PATH)
        meta.update(retention=True, archetype=a.archetype or saved["archetype"],
                    comment_catalyst=a.catalyst or saved["comment_catalyst"])
        if meta["archetype"] not in retention.ARCHETYPES or meta["comment_catalyst"] not in retention.CATALYSTS:
            raise SystemExit(f"unknown archetype or catalyst in config.json: {meta['archetype']}, {meta['comment_catalyst']}")
    (folder / "project.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    (folder / "STEPS.md").write_text(STEPS_MD.format(
        name=a.name, label="Short" if fmt == "short" else "long-form video", format=fmt, width=info["width"],
        height=info["height"], aspect=info["aspect"], out=info["out"], next_cmd=me("next", folder)), encoding="utf-8")
    print(f"made project {folder}  ({fmt}: {info['width']}x{info['height']}, {info['aspect']})")
    print(f"next: {me('next', folder)}")
    return 0


# ------------------------------------------------------------------ templates
def retention_cameras(end: int) -> list[dict]:
    """The camera set every storyboard beat cuts between: orbiting aerial, wide, tight close-up, first-person HUD."""
    both = ["player", "creeper"]
    return [
        {"name": "hook", "from": 0, "to": end, "preset": "hero_hook", "frame": {"subjects": both}},
        {"name": "aerial", "from": 0, "to": end, "frame": {"subjects": both, "size": "wide", "angle": [20, 110],
                                                           "height": 35}},
        {"name": "wide", "from": 0, "to": end, "frame": {"subjects": both, "size": "wide", "angle": [-50, -20],
                                                         "height": 14}},
        {"name": "close", "from": 0, "to": end, "frame": {"subjects": ["creeper"], "size": "close", "angle": 0,
                                                          "height": 5}},
        {"name": "hud", "from": 0, "to": end, "pov": True, "width": 1620, "height": 2880, "guiScale": 5},
    ]


def plan_template(scene: str, fmt: str, length: int, prefix: str = "") -> dict:
    """A small plan that passes `scene.py check` and films something real: a player, a mob, a floor, 3 cameras."""
    w, h = FORMATS[fmt]["width"], FORMATS[fmt]["height"]
    end = max(20, int(length))
    return {
        "name": f"{prefix}{scene}",
        "format": fmt,
        "length": end,
        "player": {"pos": [0, 0, -3], "face": [0, 1, 3], "hand": "diamond_sword"},
        "set": [{"floor": "grass_block", "from": [-8, -8], "to": [8, 8]}],
        "setup": ["gamerule mob_griefing false"],
        "mobs": [{"id": "c1", "type": "creeper", "at": [0, 0, 3], "face": "player", "ai": False}],
        "actions": [{"t": 10, "do": "walk", "to": [0, 0, -1], "id": "step_in"}],
        "cameras": [
            {"name": "hook", "from": 0, "to": end, "preset": "hero_hook", "frame": {"subjects": ["player", "creeper"]}},
            {"name": "wide", "from": 0, "to": end, "frame": {"subjects": ["player", "creeper"], "size": "wide",
                                                             "angle": [30, 50], "height": 15}},
            {"name": "close", "from": 0, "to": end, "frame": {"subjects": ["creeper"], "size": "close", "angle": 0,
                                                              "height": 5}},
        ],
        "export": {"width": w, "height": h, "fps": 30},
    }


def _norm_word(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _line_phrases(p: Project) -> list[str]:
    """The first words of every script line, as heard in words.json when it exists (edit.py matches those)."""
    lines = [ln.strip() for ln in text_of(p.f("script.txt")).splitlines() if ln.strip()]
    if not lines:
        return []
    words: list[dict] = []
    try:
        words = json.loads(p.f("words.json").read_text(encoding="utf-8"))
    except Exception:
        words = []
    seq = [_norm_word(str(w.get("w", ""))) for w in words] if words else []
    starts: list[int] = []
    if seq:
        timings = p.lines()
        for row in timings:
            t0 = float(row.get("t0", -1))
            i = next((k for k, w in enumerate(words) if abs(float(w.get("t0", -9)) - t0) < 0.006), None)
            if i is not None:
                starts.append(i)
    if not seq or len(starts) != len(lines):   # fall back on the script's own words
        seq, starts = [], []
        for ln in lines:
            toks = [t for t in (_norm_word(x) for x in ln.split()) if t]
            starts.append(len(seq))
            seq.extend(toks)
    out = []
    for i in starts:
        want = [w for w in seq[i:i + 3] if w]
        if not want:
            out.append("")
            continue
        n = sum(1 for j in range(0, i + 1) if seq[j:j + len(want)] == want)
        out.append(" ".join(want) + (f"#{n}" if n > 1 else ""))
    return out


def edit_template(p: Project) -> dict:
    phrases = _line_phrases(p)
    plans = p.plans()
    srcs, ending = [], f"{outro.SCENE}/{outro.CAMERA}"   # the outro is spoken after the voice: its shot is last
    for path, name, d in plans:
        if p.outro and path.stem == outro.SCENE:
            ending = f"{name}/{outro.CAMERA}"
            continue
        cams = [c.get("name") for c in d.get("cameras", []) if isinstance(c, dict) and c.get("name")]
        srcs.append(f"{name}/{cams[0] if cams else 'hook'}")
    if not srcs:
        srcs = ["line01/hook"]
    shots = []
    for i, ph in enumerate(phrases or [""]):
        src = srcs[min(i, len(srcs) - 1)]
        shots.append({"at": 0 if i == 0 else ph, "src": src, "start": 0})
    if p.outro:   # one unbroken shot, from the outro's first word (edit.py works out when that is)
        shots.append({"at": 0.0, "src": ending, "start": outro.START, "outro": True})
    cfg: dict[str, Any] = {
        "format": p.format,
        "voice": "voice.wav", "script": "script.txt", "words": "words.json",
        "out": p.meta.get("out") or p.fmt["out"],
        "scenes": "scenes",
        "shots": shots,
        "captions": {"style": "minecraft", "keywords": {}},
        "graphics": [],
        "sounds": [],
    }
    if p.outro:
        cfg["outro"] = True
    return cfg


def cmd_template(a: argparse.Namespace) -> int:
    if a.to:
        a.write = True
    proj: Optional[Project] = None
    try:
        proj = find_project(a.project)
    except SystemExit:
        if a.kind in ("edit", "script") or a.write:
            raise
    if a.kind == "script":
        assert proj is not None
        brand = proj.brand()
        print(retention.writing_brief(brand["archetype"], brand["comment_catalyst"]))
        print(f"\nExample of the shape (verify every fact before reusing one): "
              f"{REFS / 'examples' / (brand['archetype'] + '.txt')}")
        return 0
    if a.kind == "plan":
        if not a.scene:
            raise SystemExit("give the scene name: " + me("template", "plan", "line01", "--length", "100"))
        fmt = norm_format(a.format or (proj.format if proj else "short"))
        length = a.length
        if length is None and proj is not None and proj.retention:
            beat = next((b for b in (proj.storyboard() or {}).get("beats", []) if b["name"] == a.scene), None)
            if beat:
                length = int((beat["t1"] - beat["t0"]) * 20) + 40
        if length is None and proj is not None:   # size the scene from the voice when the line is known
            m = re.match(r"^line(\d+)$", a.scene)
            rows = proj.lines()
            if m and rows and 0 < int(m.group(1)) <= len(rows):
                length = int(rows[int(m.group(1)) - 1]["ticks"]) + 20
        prefix = f"{proj.meta.get('slug') or slug(proj.name)}-" if proj is not None else ""
        if a.scene == outro.SCENE:
            if a.length is None:   # as long as the longest of the platforms' outro lines, then the fade, then a little over
                length = outro.footage_ticks(proj.dir) if proj is not None and outro.adjective(proj.dir) \
                    else outro.DEFAULT_LENGTH
            data = outro.plan(f"{prefix}{a.scene}", fmt, FORMATS[fmt]["width"], FORMATS[fmt]["height"], length)
        else:
            data = plan_template(a.scene, fmt, length or 100, prefix=prefix)
        if proj is not None and proj.retention:
            data.update(retention=True, name=a.scene)
            if a.scene != outro.SCENE:   # the outro keeps its own camera: the player looks into it
                data["cameras"] = retention_cameras(data["length"])
            data["setup"] += ["time set 6000", "weather clear"]
        dest = proj.dir / "plans" / f"{a.scene}.json" if proj is not None else None
        if a.to and proj is not None:
            dest = (proj.dir / a.to).resolve()
    else:
        assert proj is not None
        if proj.retention:
            board = proj.storyboard()
            if board is None:
                raise SystemExit("make the storyboard first: " + me("storyboard", proj.dir))
            fails = [i["msg"] for i in storyboard.validate(board) if i["level"] == "FAIL"]
            if fails:
                raise SystemExit("storyboard.json is not valid:\n  " + "\n  ".join(fails))
            data = storyboard.compile_edit(board, proj.meta.get("out") or proj.fmt["out"])
        else:
            data = edit_template(proj)
        dest = proj.f("edit.json")
    text = json.dumps(data, indent=2) + "\n"
    if a.write:
        assert dest is not None
        if dest.exists() and not a.force:
            raise SystemExit(f"{dest} already exists (add --force to replace it)")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        print(f"wrote {dest}")
        if a.kind == "plan":
            print("now change it to show this scene's idea (keep keys you don't understand as they are), then: "
                  + me("check", proj.dir))
        else:
            print("now set each shot's \"src\" camera and \"start\" event from 5-shots.md, then: "
                  + me("edit", proj.dir, "--check"))
    else:
        sys.stdout.write(text)
    return 0


# ------------------------------------------------------------------ the step machine
def _lint(p: Project, revise: bool = False) -> dict:
    brand = p.brand()
    return retention.lint_script(p.f("script.txt").read_text(encoding="utf-8"), brand["archetype"],
                                 brand["comment_catalyst"], brand["signature_gag"], brand["wpm"], revise=revise)


def _lint_text(result: dict) -> str:
    rows = [f"revised: {c}" for c in result["changes"]]
    rows += [f"{i['level']} {i['msg']}" for i in result["issues"]]
    if result["brief"]:
        rows += ["", result["brief"]]
    return "\n".join(rows) + "\n"


def ensure_outro(p: Project) -> None:
    """The outro is not in script.txt (outro.json holds its adjective; the voice step speaks it once per platform):
    take out the old one-line outro an earlier version of the skill added."""
    script = p.f("script.txt")
    text = script.read_text(encoding="utf-8")
    if p.outro and outro.has(text):
        script.write_text(outro.strip(text), encoding="utf-8")
        print("outro: took the old outro line out of script.txt (it is spoken after the video, see outro.json)")


def _outro_issues(p: Project) -> list[str]:
    if not p.outro:
        return []
    needed = outro.footage_ticks(p.dir) if outro.voices_current(p.dir) else None
    return outro.plan_issues([(path.stem, data) for path, _name, data in p.plans()], needed)


def _script_check(p: Project) -> tuple[bool, str]:
    if not filled(p.f("script.txt"), 10):
        return False, ""
    if p.outro:
        bad = outro.folder_issues(p.dir)
        if bad:
            return False, "".join(f"{x}\n" for x in bad)
    if p.retention:
        lint = _lint(p)
        r = run_tool([ROOT / "scripts" / "check_script.py", p.f("script.txt"), "--format", p.format, "--retention",
                      "--wps", str(p.brand()["wpm"] / 60)], capture=True)
        gap = _left_out(p, "record", "script")
        return lint["ok"] and r.returncode == 0 and not gap, \
            (r.stdout or "") + (r.stderr or "") + _lint_text(lint) + \
            "".join(f"{x}\n" for x in [*gap, *leftout.warnings(p.dir)])
    r = run_tool([ROOT / "scripts" / "check_script.py", p.f("script.txt"), "--format", p.format], capture=True)
    if r.returncode != 0 and "unrecognized arguments: --format" in (r.stderr or ""):
        r = run_tool([ROOT / "scripts" / "check_script.py", p.f("script.txt"), "--wps", str(p.fmt["wps"])], capture=True)
    false = _left_out(p, "script")
    return r.returncode == 0 and not false, \
        (r.stdout or "") + (r.stderr or "") + "".join(f"{x}\n" for x in [*false, *leftout.warnings(p.dir)])


MIN_VISUAL_SCENES = 3


def _visual_issues(p: Project) -> list[str]:
    """Retention Shorts show their facts in the world (lines, counters, towers), not as flat graphs."""
    if not p.retention or not p.plans():
        return []
    built, out = 0, []
    for _path, name, data in p.plans():
        kinds = [v.get("type") for v in data.get("visuals") or [] if isinstance(v, dict)]
        if "bars" in kinds:
            out.append(f'FAIL {name}: "bars" is a graph. Use measure, counter, tower, versus or verdict instead.')
        built += any(k != "bars" for k in kinds)
    if built < MIN_VISUAL_SCENES:
        out.append(f'FAIL only {built} of {len(p.plans())} plans have an in-world visual; {MIN_VISUAL_SCENES} at least. Add '
                   '"visuals" (engine/README.md, Visuals): measure (a line with its length), counter, stat, tower, '
                   'versus, verdict, path, area, ripple_rings.')
    return out


def _plans_check(p: Project) -> tuple[bool, str]:
    files = p.plan_files()
    if not files:
        return False, ""
    r = run_tool([TOOLS / "scene.py", "check", *files, "--format", p.format], capture=True)
    if r.returncode != 0 and "unrecognized arguments" in (r.stderr or ""):
        r = run_tool([TOOLS / "scene.py", "check", *files], capture=True)
    issues = _visual_issues(p) + _outro_issues(p) + _left_out(p, "plans")
    return r.returncode == 0 and not issues, "\n".join([((r.stdout or "") + (r.stderr or "")).strip(), *issues]).strip()


def _scene_state(p: Project) -> tuple[list[str], list[str], list[str]]:
    """(filmed and fresh, needs filming, qa notes) per plan."""
    ok, todo, notes = [], [], []
    for path, name, _d in p.plans():
        out = p.scenes / name
        used = out / "cameras_used.json"
        cams: list[str] = []
        try:
            cams = [c["name"] for c in json.loads(used.read_text(encoding="utf-8"))]
        except Exception:
            cams = []
        fresh = bool(cams) and all((out / f"{c}.mp4").exists() for c in cams) and mtime(out / "plan.json") >= mtime(path)
        (ok if fresh else todo).append(name)
        qa = out / "qa.json"
        if fresh and qa.exists():
            try:
                rep = json.loads(qa.read_text(encoding="utf-8"))
                levels = [i.get("level") for i in rep.get("issues", [])]
                nf, nw = levels.count("FAIL"), levels.count("WARN")
                if nf or nw:
                    notes.append(f"{name}: {nf} FAIL, {nw} WARN (see {qa})")
            except Exception:
                pass
    return ok, todo, notes


def _video_qa(p: Project) -> tuple[int, int, Path]:
    v = p.video()
    qa = v.with_name(v.stem + "_qa.json")
    try:
        rep = json.loads(qa.read_text(encoding="utf-8"))
        levels = [i.get("level") for i in rep.get("issues", [])]
        return levels.count("FAIL"), levels.count("WARN"), qa
    except Exception:
        return 0, 0, qa


def _pack_ok(p: Project) -> bool:
    try:
        pack = json.loads(p.f("publish_pack.json").read_text(encoding="utf-8"))
        return not publish.validate(pack, p.f("script.txt").read_text(encoding="utf-8"))
    except Exception:
        return False


def _audit_ok(p: Project) -> bool:
    v = p.video()
    report = v.with_name(v.stem + "_audit.json")
    try:
        return mtime(report) >= mtime(v) and json.loads(report.read_text(encoding="utf-8"))["ok"]
    except Exception:
        return False


def _left_out(p: Project, *parts: str) -> list[str]:
    """No video claims "the only way" or "the best"; retention Shorts also leave one obvious answer unsaid
    (references/left-out.md)."""
    parts = parts or leftout.PARTS
    if not p.retention or not p.brand().get("leave_one_out", True):
        parts = tuple(x for x in parts if x != "record")
    return leftout.check(p.dir, parts) if parts else []


def status(p: Project) -> tuple[list[bool], dict]:
    """Which of the 9 steps are done, plus what the checks found."""
    found: dict[str, Any] = {}
    done = [False] * 9
    found["left_out"] = _left_out(p, "record")
    done[0] = filled(p.f("1-topic.md")) and not found["left_out"]
    done[1] = filled(p.f("2-facts.md"))
    sc_ok, sc_out = _script_check(p)
    found["script"] = sc_out
    done[2] = sc_ok
    done[3] = (p.f("voice.wav").exists() and p.f("words.json").exists()
               and mtime(p.f("voice.wav")) >= mtime(p.f("script.txt"))
               and (not p.outro or outro.voices_current(p.dir)))
    if done[3] and mtime(p.f("lines.json")) < mtime(p.f("words.json")):
        write_lines(p, quiet=True)   # the voice was made with tts.py directly: add the line timings
    board = p.storyboard() if p.retention else None
    if p.retention:
        issues = storyboard.validate(board) if board else []
        found["board"] = [f"{i['level']} {i['msg']}" for i in issues]
        done[4] = bool(board) and not any(i["level"] == "FAIL" or "TODO" in i["msg"] for i in issues) \
            and mtime(p.f("storyboard.json")) >= mtime(p.f("voice.wav"))
    else:
        done[4] = filled(p.f("5-shots.md"))
    pl_ok, pl_out = _plans_check(p)
    found["plans"] = pl_out
    done[5] = pl_ok
    if p.retention and board and pl_ok:
        scenes = {s["src"].split("/")[0] for s in board.get("shots", []) if "/" in str(s.get("src"))}
        missing = sorted(scenes - {x[0].stem for x in p.plans()})
        found["missing_plans"] = missing
        done[5] = not missing
    filmed, todo, notes = _scene_state(p)
    found["filmed"], found["todo"], found["scene_qa"] = filmed, todo, notes
    done[6] = bool(filmed) and not todo
    v = p.video()
    scene_mp4s = [mtime(x) for x in p.scenes.glob("*/*.mp4")] if p.scenes.is_dir() else []
    outro_files = [mtime(p.f(outro.voice_names(v)["voice"])) for v in outro.VARIANTS] if p.outro else []
    newest_input = max([mtime(p.f("edit.json")), mtime(p.f("voice.wav"))] + outro_files + scene_mp4s)
    done[7] = p.f("edit.json").exists() and v.exists() and mtime(v) >= newest_input
    nf, nw, qa = _video_qa(p)
    found["video_qa"] = (nf, nw, qa)
    if p.retention:
        done[8] = done[7] and nf == 0 and _pack_ok(p) and _audit_ok(p) and not _left_out(p)
    else:
        done[8] = done[7] and filled(p.f("9-upload.md")) and nf == 0 and not _left_out(p, "pack")
    # a step only counts when every step before it is done (a stale voice makes the plans stale too)
    for i in range(1, 9):
        if not done[i - 1]:
            done[i] = False
    return done, found


def ref(name: str, extra: str = "") -> str:
    return q(REFS / name) + (f" ({extra})" if extra else "")


def step_text(i: int, p: Project, found: dict) -> list[str]:
    fmt, d = p.format, p.dir
    wide = fmt == "wide"
    wide_ref = [f"Also read: {ref('wide.md')} (what changes for 16:9 long-form)"] if wide else []
    words_target = "350-2500 words (3-15 min)" if wide else "115-250 words (30-70 s)"
    if p.retention and i in (2, 4, 5, 7, 8):
        return retention_step(i, p, found)
    if i == 0:
        first = [f"Also read: {ref('left-out.md')}",
                 f"First write {q(d / leftout.FILE)}: the video's question, what a casual player would answer, and the",
                 "obvious answer the video will leave unsaid. Do this before the script."] if p.retention else []
        return first + found.get("left_out", []) + [f"Read: {ref('topics.md')}"] + wide_ref + [
            "Do:",
            "  1. Invent 3-5 topic ideas players WANT (netherite, diamonds, traps, escapes, the Warden...).",
            f"  2. Check each is not already done: {cmd_line(ROOT / 'scripts' / 'yt_search.py', '<idea in a few words>')}",
            "  3. Pick the best one. In autopilot pick it yourself; only ask the user if they asked to choose.",
            f"  4. Write {q(d / '1-topic.md')} with 5 lines: Title, Format, Hook (sentence one, word for word),",
            "     Why players want it, The twist nobody guesses.",
            "Done when: 1-topic.md exists with those 5 lines.",
        ]
    if i == 1:
        return [f"Read: {ref('script.md', 'Part 1: Facts')}", "Do:",
                "  1. List every number and every 'this happens' claim the video will say.",
                "  2. For each one write its source: a Minecraft Wiki section, or an in-game test you ran.",
                f"     A test: {me('template', 'plan', 'fact01', '--length', '200', '--to', 'facts/fact01.json')}",
                "     then change it to set up the claim, and record it (no video, just the log):",
                f"     {cmd_line(TOOLS / 'scene.py', 'run', d / 'facts' / 'fact01.json', '--record', '--keep-open', '--out', d / 'facts')}",
                "     The numbers are in facts/<scene>/log.json (events, and positions/XP/health per tick).",
                "  3. Mark anything you could not confirm as UNCONFIRMED. It must NOT be said in the video.",
                f"  4. Write all of it to {q(d / '2-facts.md')} (claim | source | edition/version).",
                "Done when: 2-facts.md lists every claim with a source."]
    if i == 2:
        lines = [f"Read: {ref('script.md', 'Parts 2 and 3')}"] + wide_ref + ["Do:",
                 f"  1. Write {q(d / 'script.txt')}: plain text, ONE sentence per line, {words_target}.",
                 "  2. Line 1 is the hook: the surprising number or question. No greeting, no 'hey guys'.",
                 "  3. Only facts from 2-facts.md. No 'maybe', 'might', 'I think'. End on a twist. Write no outro in the",
                 f"     script: it is spoken after the video, see {q(d / outro.FILE)} below.",
                 f"     Write {q(d / outro.FILE)}: {{\"adjective\": \"noob\"}}  ({outro.OUTRO_HINT})",
                 f"  4. Run the check and fix every FAIL and WARN, then run it again:",
                 f"     {me('script', d)}"]
        out = (found.get("script") or "").strip()
        if out:
            lines += ["Last check said:"] + ["  " + ln for ln in out.splitlines()[-12:]]
        lines.append("Done when: the check prints no FAIL.")
        return lines
    if i == 3:
        return [f"Read: {ref('tts.md')} only if this fails.", "Do: make the voice and the word timings:",
                f"  {me('voice', d)}",
                "  It uses the voice the user configured (or the free 'edge' voice). Don't pick a provider unless the",
                "  user asked for one. It writes voice.wav, words.json and lines.json (each line's start, end and",
                "  length in ticks: 20 ticks = 1 second), and the outro voices for YouTube and Instagram (outro.yt.wav,",
                "  outro.ig.wav, with their lengths in outro.json).",
                "Done when: voice.wav, words.json, lines.json, outro.yt.wav and outro.ig.wav exist."]
    if i == 4:
        rows = p.lines()
        lines = [f"Read: {ref('shots.md')}"] + wide_ref + ["Do:",
                 f"  1. Write {q(d / '5-shots.md')}: a table with one row per script line:",
                 "     | # | Words (exact) | On screen | Build (prop / graphic / effect) | Scene / camera |",
                 "  2. Every row shows what its words say, at that moment, with something built or happening.",
                 f"  3. Group lines that happen in the same place into one scene (line01, line02, ...). Cut {p.fmt['cut']}."]
        if p.outro:
            lines.append(f'  4. The last line is the outro: its scene is "{outro.SCENE}". You choose only its set.')
        if rows:
            lines.append("Line lengths from the voice (use them to size each scene's \"length\" in ticks):")
            for r in rows[:40]:
                lines.append(f"  L{int(r['line']):02d} {float(r['t0']):6.2f}-{float(r['t1']):6.2f}s  {int(r['ticks']):4d} ticks  {r.get('text', '')[:60]}")
        lines.append("Done when: 5-shots.md has a row for every line.")
        return lines
    if i == 5:
        lines = [f"Read: {ref('plans.md')}"] + wide_ref + [
                 f"Field reference (look up only what you need): {q(ENGINE / 'README.md')}", "Do:",
                 "  1. For each scene in 5-shots.md, start from a working template (it sizes the length from lines.json):",
                 f"     {me('template', 'plan', 'line01', '--write')}",
                 "  2. Change the set, player, mobs, actions and cameras to show that scene. Keep every scene's",
                 "     \"format\" as it is. Keep the name prefix (it keeps scenes of different projects apart).",
                 f"     The last scene is the outro: {me('template', 'plan', outro.SCENE, '--write')}. Change only",
                 "     its \"set\" / \"stage\", to match the video's world. Keep its actions and camera.",
                 "  3. Validate all plans (fast, Minecraft not needed) and fix every error it prints:",
                 f"     {me('check', d)}"]
        out = (found.get("plans") or "").strip()
        if out:
            lines += ["Last check said:"] + ["  " + ln for ln in out.splitlines()[-12:]]
        lines.append("Done when: the check prints OK for every plan.")
        return lines
    if i == 6:
        todo = found.get("todo") or []
        lines = [f"Read: {ref('plans.md', 'Recording')}",
                 "A Minecraft window opens and acts by itself. Tell the user not to touch it until it's done.", "Do:",
                 "  1. Preview (records first if needed; quarter size; the game stays open):",
                 f"     {me('preview', d)}",
                 "  2. Open every *_sheet.jpg it prints. Subject in frame? Nothing blocking the view? If not, fix the",
                 "     plan (or scenes/<scene>/cameras.json) and preview again.",
                 "  3. Film the real export once the sheets look right:",
                 f"     {me('film', d)}",
                 "  4. Read every 'QA' and 'smooth:' line it prints. Fix FAIL items (they're visible bugs: teleports,",
                 "     jitter, black frames...) and film again. Look at WARN seconds in the video yourself."]
        if todo:
            lines.append(f"Scenes still to film: {', '.join(todo)}")
        for n in found.get("scene_qa") or []:
            lines.append(f"QA found: {n}")
        lines.append("Done when: every scene is exported (scenes/<scene>/*.mp4) after its last plan change.")
        return lines
    if i == 7:
        return [f"Read: {ref('edit.md')}"] + wide_ref + ["Do:",
                f"  1. Make a starting edit.json (one shot per script line): {me('template', 'edit', '--write')}",
                "  2. Pick each shot's camera from 5-shots.md: \"src\": \"<scene>/<camera>\". Set \"start\" to the logged",
                "     event that shows the action (the film step printed each scene's events, e.g. \"creeper#1.swell_start-0.3\").",
                "  3. Add caption colours (\"keywords\"), graphics and sounds only where 5-shots.md asks for them.",
                f"  4. Dry-run, fix every error, then render: {me('edit', d, '--check')}  then  {me('edit', d)}",
                "  5. Read the QA lines it prints at the end and open the *_cuts.png sheet it writes.",
                "Done when: the video exists and is newer than edit.json, the voice and the scenes."]
    nf, nw, qa = found.get("video_qa") or (0, 0, Path("?"))
    lines = [f"Read: {ref('review.md')}", "Do:",
             f"  1. Fix every QA FAIL ({nf} now) in {q(qa)}; look at every WARN second ({nw} now). Re-run "
             f"{me('qa', d)} after fixing.",
             "  2. Go through the review.md checklist. List the 3 worst problems and fix them.",
             f"  3. Write {q(d / '9-upload.md')}: Title, Description (say if a shot is a recreation), Tags.",
             f"  4. Close the game: {me('stop')}"]
    lines.append("Done when: no QA FAIL and 9-upload.md exists. Then give the user the video and 9-upload.md.")
    return lines


def retention_step(i: int, p: Project, found: dict) -> list[str]:
    d = p.dir
    if i == 2:
        lines = [f"Read: {ref('archetypes.md')}", "Do:",
                 f"  1. Get the writing brief: {me('template', 'script', '--project', d)}",
                 f"  2. Write {q(d / 'script.txt')}: 6 paragraphs (blank line between beats), one sentence per line,",
                 f"     {retention.WORDS_MIN}-{retention.WORDS_MAX} words. Only facts from 2-facts.md.",
                 f"  3. Write {q(d / outro.FILE)}: {{\"adjective\": \"noob\"}}  ({outro.OUTRO_HINT})",
                 f"  4. Lint it (mechanical fixes are applied for you): {me('script', d)}",
                 "     Rewrite whatever still FAILs and lint again."]
        lines += ["Last check said:"] + ["  " + ln for ln in (found.get("script") or "").strip().splitlines()[-20:]] \
            if found.get("script") else []
        return lines + ["Done when: the lint prints no FAIL."]
    if i == 4:
        return ([f"Read: {ref('archetypes.md', 'Storyboard')} and {ref('shots.md')}", "Do:",
                 f"  1. Generate the storyboard from the voice: {me('storyboard', d)}",
                 "  2. Edit storyboard.json: fill the frame_0_hook_shot description and every on_screen, saying what is built or",
                 "     measured in the world. Screen overlays are rare accents (3 at most); no flat graphs.",
                 f"  3. Validate: {me('storyboard', d, '--check')}"]
                + [f"  {x}" for x in (found.get("board") or [])[:10]]
                + ["Done when: the check has no FAIL and no TODO."])
    if i == 5:
        lines = [f"Read: {ref('plans.md')}", "Do:",
                 "  1. One plan per beat, from the template (it has the aerial, wide, close and hud cameras):"]
        lines += [f"     {me('template', 'plan', beat, '--write', '--project', d)}" for beat in retention.BEATS]
        if p.outro:
            lines += [f"     {me('template', 'plan', outro.SCENE, '--write', '--project', d)}",
                      "     The outro: change only its \"set\" / \"stage\" to match the video's world. Keep its actions",
                      "     and camera (the player jumps and punches the air, looking into the lens)."]
        lines += ["  2. Build what the storyboard's on_screen says in each, in 3D: at least 3 plans with \"visuals\" (measure = a",
                  "     line with its length, counter/stat = a number, tower = amounts, versus, verdict, path). Never \"bars\".",
                  f"  3. Validate: {me('check', d)}"]
        if found.get("missing_plans"):
            lines.append(f"Plans still missing: {', '.join(found['missing_plans'])}")
        lines += ["  " + ln for ln in (found.get("plans") or "").strip().splitlines()[-12:]]
        return lines + ["Done when: the check prints OK for every beat's plan."]
    if i == 7:
        return [f"Read: {ref('edit.md')}", "Do:",
                f"  1. Compile the storyboard: {me('template', 'edit', '--write', '--project', d)} (--force to redo)",
                "  2. Colour the key words of script.txt in edit.json (\"captions\": \"keywords\"): one per idea, in the colour",
                "     code of edit.md, e.g. {\"creeper\": \"r\", \"twelve\": \"y\", \"never\": \"g\"}. Never leave it empty.",
                f"  3. Dry-run, then render: {me('edit', d, '--check')}  then  {me('edit', d)}",
                "  4. Read the QA and AUDIT lines and open <out>_cuts.png and <out>_safezone.png.",
                "Done when: the video exists and is newer than edit.json, the voice and the scenes."]
    nf, nw, qa = found.get("video_qa") or (0, 0, Path("?"))
    return [f"Read: {ref('review.md')}", "Do:",
            f"  1. Fix every QA FAIL ({nf} now) in {q(qa)}; watch every WARN second ({nw} now).",
            f"  2. Run the audit and fix every FAIL: {me('audit', d)}",
            f"  3. Make the publish pack: {me('publish', d)}",
            f"  4. Close the game: {me('stop')}",
            "Done when: no QA or AUDIT FAIL and publish_pack.json passes. Then give the user the video and the pack."]


def cmd_next(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    done, found = status(p)
    names = ["topic", "facts", "script", "voice", "shots", "plans", "film", "edit", "review"]
    print(f"ai-mc-shorts project: {p.name}  [{p.format}: {p.fmt['width']}x{p.fmt['height']}, {p.fmt['aspect']}, "
          f"{'55-62 s' if p.retention else p.fmt['seconds']}]")
    print(f"folder: {p.dir}")
    print("progress: " + "  ".join(f"[{'x' if ok else ' '}] {k + 1} {n}" for k, (ok, n) in enumerate(zip(done, names))))
    if all(done):
        last = p.f("publish_pack.md" if p.retention else "9-upload.md")
        files = [f"{p.video()} (YouTube: like, subscribe)", f"{ending.variant_path(p.video(), 'ig')} (Instagram: like, follow)"] \
            if p.outro else [str(p.video())]
        print(f"\nALL DONE. Deliver {' and '.join(files)} and {last} to the user. (Game closed? {me('stop')})")
        return 0
    i = done.index(False)
    print(f"\nNEXT = STEP {i + 1} of 9: {names[i].upper()}")
    for ln in step_text(i, p, found):
        print(ln)
    print(f"\nWhen that's done, run: {me('next', p.dir)}")
    return 0


# ------------------------------------------------------------------ wrappers around the engine tools
def _select_plans(p: Project, names: list[str]) -> list[tuple[Path, str, dict]]:
    plans = p.plans()
    if not plans:
        raise SystemExit(f"no plans in {p.dir / 'plans'}. Start one with: {me('template', 'plan', 'line01', '--write')}")
    if not names:
        return plans
    pick = [x for x in plans if x[1] in names or x[0].stem in names]
    missing = [n for n in names if not any(n in (x[1], x[0].stem) for x in plans)]
    if missing:
        raise SystemExit(f"no plan named {', '.join(missing)} (plans: {', '.join(x[0].stem for x in plans)})")
    return pick


def cmd_script(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    if not p.f("script.txt").exists():
        raise SystemExit(f"write {p.f('script.txt')} first (one sentence per line)")
    ensure_outro(p)
    if p.retention:   # auto-revise what is mechanical, keeping the writer's original
        result = _lint(p, revise=True)
        if result["changes"]:
            backup = p.f("script.orig.txt")
            if not backup.exists():
                backup.write_text(p.f("script.txt").read_text(encoding="utf-8"), encoding="utf-8")
            p.f("script.txt").write_text(result["revised"], encoding="utf-8")
            for change in result["changes"]:
                print(f"revised: {change}")
    ok, out = _script_check(p)
    print(out.rstrip())
    print("script: OK" if ok else "script: fix every FAIL above, then run this again")
    return 0 if ok else 1


def tts_args(p: Project, extra: list[str], script: Path, wav: Path, words: Path) -> list[Any]:
    """The tts.py call that speaks *script* the way this project's voice is set up (the video and its outro alike)."""
    cfg = load_skill_config()
    tts_cfg = cfg.get("tts") if isinstance(cfg.get("tts"), dict) else {}
    args: list[Any] = [TOOLS / "tts.py", "speak", script, "--out", wav, "--words", words]
    if "--provider" not in extra and tts_cfg.get("provider"):
        args += ["--provider", str(tts_cfg["provider"])]
    if "--voice" not in extra and tts_cfg.get("voice"):
        args += ["--voice", str(tts_cfg["voice"])]
    if p.retention:
        if "--wpm" not in extra:
            args += ["--wpm", str(p.brand()["wpm"])]
        provider = extra[extra.index("--provider") + 1] if "--provider" in extra[:-1] else tts_cfg.get("provider", "edge")
        if provider == "edge" and "--voice" not in extra and not tts_cfg.get("voice"):
            args += ["--voice", "en-US-ChristopherNeural"]   # calm, even, authoritative
    args.extend(extra)
    return args


def cmd_voice(a: argparse.Namespace, extra: list[str]) -> int:
    p = find_project(a.project)
    if not filled(p.f("script.txt"), 10):
        raise SystemExit(f"write {p.f('script.txt')} first")
    ensure_outro(p)
    if p.outro:
        bad = outro.folder_issues(p.dir)
        if bad:
            print("\n".join(bad))
            return 1
    r = run_tool(tts_args(p, extra, p.f("script.txt"), p.f("voice.wav"), p.f("words.json")))
    if r.returncode != 0:
        print(f"voice: failed (see above). Providers and fixes: {REFS / 'tts.md'}")
        return r.returncode
    write_lines(p)
    if p.outro:   # the outro is said once per platform, in the same voice: the footage under it is filmed once
        word = outro.adjective(p.dir) or ""
        for v in outro.VARIANTS:
            names = outro.voice_names(v)
            p.f(names["text"]).write_text(outro.line(v, word) + "\n", encoding="utf-8")
            r = run_tool(tts_args(p, extra, p.f(names["text"]), p.f(names["voice"]), p.f(names["words"])))
            if r.returncode != 0:
                print(f"voice: the {outro.NAMES[v]} outro failed (see above). Providers and fixes: {REFS / 'tts.md'}")
                return r.returncode
        info = outro.write_info(p.dir)
        print("outro voices: " + ", ".join(f"{outro.NAMES[v]} {info[v]['seconds']:.1f} s" for v in outro.VARIANTS)
              + f" (outro.json); the outro scene needs {outro.footage_ticks(p.dir)} ticks of footage")
    return 0


def write_lines(p: Project, quiet: bool = False) -> None:
    """lines.json: each script line's start, end, length and ticks, kept next to the script for sizing plans."""
    say = (lambda *_a: None) if quiet else print
    try:
        words = json.loads(p.f("words.json").read_text(encoding="utf-8"))
    except Exception:
        say("voice: no words.json (this voice gave no word timings and Whisper isn't installed). Add word timings with "
              f"{cmd_line(TOOLS / 'scene.py', 'setup', '--whisper')} and run the voice step again.")
        return
    sys.path.insert(0, str(TOOLS))
    try:
        import tts  # type: ignore[import-not-found]
        rows = tts.summarize_script_timings(text_of(p.f("script.txt")), words)
    except Exception as e:   # the timing summary is a convenience: never fail the voice step over it
        say(f"voice: couldn't work out line timings ({e})")
        return
    p.f("lines.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    total = max((float(w.get("t1", 0)) for w in words), default=0.0)
    say(f"lines: {p.f('lines.json')} ({len(rows)} lines, voice {total:.1f} s = {round(total * 20)} ticks)")


def cmd_check(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    files = [x[0] for x in _select_plans(p, [])]
    r = run_tool([TOOLS / "scene.py", "check", *files, "--format", p.format])
    issues = _visual_issues(p) + _outro_issues(p) + _left_out(p, "plans")
    for line in issues:
        print(line)
    return r.returncode or int(bool(issues))


def cmd_preview(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    files = [x[0] for x in _select_plans(p, a.scenes)]
    args = [TOOLS / "scene.py", "run", *files, "--preview", "--keep-open", "--out", p.scenes, "--format", p.format]
    if is_headless(a.headless):
        args.append("--headless")
    rc = render(p, "preview", [args], a.verbose, scenes=len(files))
    if a.verbose:
        print(f"\npreview sheets: {p.scenes}/<scene>/preview/*_sheet.jpg. Look at every one, then: {me('film', p.dir)}")
    return rc


def cmd_film(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    chosen = _select_plans(p, a.scenes)
    have = [x[0] for x in chosen if mtime(p.scenes / x[1] / "replay.zip") >= mtime(x[0]) > 0
            and (p.scenes / x[1] / "log.json").exists()]
    fresh = [x[0] for x in chosen if x[0] not in have]
    common = ["--out", p.scenes, "--format", p.format, "--keep-open"] + (["--headless"] if is_headless(a.headless) else [])
    runs = []
    if fresh:   # never recorded, or the plan changed since: record + export
        runs.append([TOOLS / "scene.py", "run", *fresh, *common])
    if have:    # recorded with the current plan: export the cameras again from the saved replay
        runs.append([TOOLS / "scene.py", "run", *have, "--export", *common])
    rc = render(p, "film", runs, a.verbose, scenes=len(chosen))
    if a.verbose:
        print(f"\nfilm: {'done' if rc == 0 else 'some scenes FAILED (see above)'}. The game is still open for quick re-films; "
              f"close it with {me('stop')} when you're finished. Next: {me('next', p.dir)}")
    return rc


def migrate_edit(p: Project) -> None:
    """An edit.json made when the outro was the script's last line: its last shot starts on those words, which are no
    longer in the voice. Mark it as the outro shot, which starts after the voice."""
    cfg = p.edit_cfg()
    shots = cfg.get("shots") or []
    if not (p.outro and shots and not cfg.get("outro") and shots[-1].get("src", "").split("/")[0].endswith(outro.SCENE)):
        return
    shots[-1].update(at=0.0, outro=True)
    cfg["outro"] = True
    p.f("edit.json").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    print("edit.json: the last shot is now marked as the outro (it starts after the voice, on the outro's first word)")


def cmd_edit(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    if not p.f("edit.json").exists():
        raise SystemExit(f"no edit.json yet. Make a starting one: {me('template', 'edit', '--write')}")
    migrate_edit(p)
    gap = _left_out(p)
    if gap:
        print("\n".join(gap))
        return 1
    args = [TOOLS / "edit.py", p.f("edit.json")] + (["--check"] if a.check else [])
    mc_dir = a.mc_dir or load_skill_config().get("mc_dir")
    if mc_dir:
        args += ["--mc-dir", mc_dir]
    if a.check:
        return run_tool(args).returncode
    return render(p, "edit", [args], a.verbose)


def cmd_qa(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    targets: list[Any] = [p.scenes / name for _path, name, _d in p.plans() if (p.scenes / name / "log.json").exists()]
    if p.video().exists() and p.f("edit.json").exists():
        targets.append(p.f("edit.json"))
    if not targets:
        print("qa: nothing filmed or edited yet")
        return 0
    return run_tool([TOOLS / "qa.py", *targets]).returncode


def cmd_storyboard(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    dest = p.f("storyboard.json")
    if not a.check:
        if dest.exists() and not a.force:
            raise SystemExit(f"{dest} already exists (--check to validate it, --force to regenerate it)")
        if not p.f("script.txt").exists():
            raise SystemExit(f"write {p.f('script.txt')} first")
        try:
            words = json.loads(p.f("words.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            words = None
            print("note: no words.json yet, so timings are estimated; regenerate after the voice step")
        spoken = {v: outro.seconds(p.dir, v) for v in outro.VARIANTS} if p.outro else {}
        board = storyboard.generate(p.f("script.txt").read_text(encoding="utf-8"), p.brand()["archetype"], words,
                                    p.brand()["wpm"], spoken if all(spoken.values()) else None)
        dest.write_text(json.dumps(board, indent=1) + "\n", encoding="utf-8")
        print(f"wrote {dest} ({len(board['shots'])} shots, {board['duration']:.1f} s)")
    board = p.storyboard()
    if board is None:
        raise SystemExit(f"{dest} is missing or not valid JSON")
    issues = storyboard.validate(board)
    for i in issues:
        print(f"{i['level']} {i['msg']}")
    failed = any(i["level"] == "FAIL" for i in issues)
    print("storyboard: fix every FAIL" if failed else "storyboard: OK")
    return 1 if failed else 0


def cmd_publish(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    if not p.f("script.txt").exists():
        raise SystemExit(f"write {p.f('script.txt')} first")
    brand = p.brand()
    pack = None
    if p.f("publish_pack.json").exists() and not a.force:   # keep hand edits; just check them
        pack = json.loads(p.f("publish_pack.json").read_text(encoding="utf-8"))
    pack, errs = publish.write(p.dir, p.f("script.txt").read_text(encoding="utf-8"), brand["archetype"],
                               brand["comment_catalyst"], pack)
    errs = errs + [x[5:] for x in _left_out(p, "record", "script", "pack")]
    print(publish.to_markdown(pack))
    for e in errs:
        print(f"FAIL {e}")
    return 1 if errs else 0


def cmd_audit(a: argparse.Namespace) -> int:
    p = find_project(a.project)
    args: list[Any] = [TOOLS / "qa_audit.py", p.video(), "--strict"]
    if p.f("voice.wav").exists():
        args += ["--voice", p.f("voice.wav")]
    return run_tool(args).returncode


def cmd_dryrun(a: argparse.Namespace) -> int:
    """Everything that needs no game, voice or video, for each archetype, from the example scripts."""
    root = Path(a.out).expanduser().resolve() if a.out else default_parent() / "dryrun"
    rc = 0
    for name in retention.ARCHETYPES:
        script = (REFS / "examples" / f"{name}.txt").read_text(encoding="utf-8")
        folder = root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "script.txt").write_text(script, encoding="utf-8")
        lint = retention.lint_script(script, name)
        board = storyboard.generate(script, name)
        (folder / "storyboard.json").write_text(json.dumps(board, indent=1) + "\n", encoding="utf-8")
        board_fails = [i["msg"] for i in storyboard.validate(board) if i["level"] == "FAIL"]
        edit = storyboard.compile_edit(board)
        (folder / "edit.json").write_text(json.dumps(edit, indent=1) + "\n", encoding="utf-8")
        _pack, pack_errs = publish.write(folder, script, name, retention.DEFAULT_CATALYST)
        errs = [i["msg"] for i in lint["issues"] if i["level"] == "FAIL"] + board_fails + pack_errs
        lengths = [s["t1"] - s["t0"] for s in board["shots"]]
        print(f"{'FAIL' if errs else 'OK  '} {name:20s} {len(retention.words_of(script))} words, "
              f"{board['duration']:.1f} s, {len(lengths)} shots (avg {sum(lengths) / len(lengths):.2f} s, "
              f"max {max(lengths):.2f} s) -> {folder}")
        for e in errs:
            print(f"     {e}")
        rc |= bool(errs)
    return rc


def _configure_tts_tool(provider: str, *, voice: Optional[str] = None, api_key: Optional[str] = None,
                        base_url: Optional[str] = None) -> int:
    args: list[Any] = [TOOLS / "tts.py", "setup", "--provider", provider, "--set-default"]
    if voice:
        args += ["--voice", voice]
    if api_key:
        args += ["--api-key", api_key]
    if base_url:
        args += ["--base-url", base_url]
    return run_tool(args).returncode


def cmd_config(a: argparse.Namespace) -> int:
    if a.reset:
        if CONFIG_PATH.exists():
            CONFIG_PATH.unlink()
        print(f"config: reset ({CONFIG_PATH} removed)")
        return 0
    updates: dict[str, Any] = {}
    if a.headless is not None:
        updates["headless"] = a.headless
    if a.shaders is not None:
        updates["shaders"] = a.shaders
    if a.mc_dir is not None:
        updates["mc_dir"] = a.mc_dir or None
    if a.projects_dir is not None:
        updates["projects_dir"] = a.projects_dir or None
    tts_updates: dict[str, Any] = {}
    if a.tts is not None:
        tts_updates["provider"] = a.tts.strip().lower()
    if a.voice is not None:
        tts_updates["voice"] = a.voice or None
    if tts_updates:
        updates["tts"] = tts_updates
    brand = dict(load_skill_config().get("retention") or {})
    for key, val in (("archetype", a.archetype), ("comment_catalyst", a.catalyst), ("bgm", a.bgm)):
        if val is not None:
            brand[key] = val
    if a.signature_gag is not None or a.gag_name is not None:
        gag = dict(brand.get("signature_gag") or {})
        if a.signature_gag is not None:
            gag["enabled"] = a.signature_gag == "on"
        if a.gag_name is not None:
            gag["name"] = a.gag_name
        brand["signature_gag"] = gag
    if brand != (load_skill_config().get("retention") or {}):
        updates["retention"] = brand

    if updates:
        save_skill_config(updates)
        print(f"config: saved to {CONFIG_PATH}")

    cfg = load_skill_config()
    if a.tts or a.voice or a.api_key or a.base_url:
        prov = str((cfg.get("tts") or {}).get("provider") or "edge")
        if prov != "none":
            rc = _configure_tts_tool(prov, voice=a.voice, api_key=a.api_key, base_url=a.base_url)
            if rc != 0:
                return rc

    if not updates or a.show:
        print(f"config file: {CONFIG_PATH} ({'exists' if CONFIG_PATH.exists() else 'using defaults'})")
        print(json.dumps(cfg or {"headless": False, "shaders": True, "tts": {"provider": "edge"}}, indent=2))
    return 0


def cmd_setup(a: argparse.Namespace, extra: list[str]) -> int:
    cfg = load_skill_config()
    cur_tts = cfg.get("tts") if isinstance(cfg.get("tts"), dict) else {}
    provider = (a.tts or str(cur_tts.get("provider") or "edge")).strip().lower()

    updates: dict[str, Any] = {"tts": {"provider": provider}}
    if a.headless is not None:
        updates["headless"] = a.headless
    if a.no_shaders:
        updates["shaders"] = False
    elif "shaders" not in cfg:
        updates["shaders"] = True
    if a.voice is not None:
        updates["tts"]["voice"] = a.voice or None
    if a.mc_dir is not None:
        updates["mc_dir"] = a.mc_dir or None
    if a.projects_dir is not None:
        updates["projects_dir"] = a.projects_dir or None
    save_skill_config(updates)

    scene_args: list[Any] = [TOOLS / "scene.py", "setup", "--tts", provider]
    if provider != "none":
        scene_args.append("--set-tts-default")
    if a.no_shaders:
        scene_args.append("--no-shaders")
    if a.whisper:
        scene_args.append("--whisper")
    scene_args.extend(extra)
    rc = run_tool(scene_args).returncode

    if rc == 0 and provider != "none" and (a.voice or a.api_key or a.base_url):
        rc |= _configure_tts_tool(provider, voice=a.voice, api_key=a.api_key, base_url=a.base_url)

    print(f"\nconfig saved: {CONFIG_PATH}")
    print(f"next: {me('doctor')}")
    return rc


def passthrough(tool: str, sub: str, extra: list[str]) -> int:
    return run_tool([TOOLS / tool, sub, *extra]).returncode


# ------------------------------------------------------------------ main
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="mcs.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new", help="make a project folder")
    n.add_argument("name")
    n.add_argument("--format", default="short", help="short (9:16 Shorts, default) or wide (16:9 long-form)")
    n.add_argument("--dir", help="parent folder (default: the current folder)")
    n.add_argument("--force", action="store_true")
    n.add_argument("--archetype", choices=list(retention.ARCHETYPES), help="script format (default: config, else "
                                                                           "exploit_compact)")
    n.add_argument("--catalyst", choices=list(retention.CATALYSTS), help="how the closer drives comments")
    n.add_argument("--no-retention", action="store_true", help="the older short style, without the retention rules")
    b = sub.add_parser("storyboard", help="make or validate storyboard.json")
    b.add_argument("project", nargs="?")
    b.add_argument("--check", action="store_true")
    b.add_argument("--force", action="store_true")
    pb = sub.add_parser("publish", help="make or check the publish pack")
    pb.add_argument("project", nargs="?")
    pb.add_argument("--force", action="store_true", help="regenerate over an existing pack")
    au = sub.add_parser("audit", help="post-render QA audit")
    au.add_argument("project", nargs="?")
    dr = sub.add_parser("dryrun", help="storyboards and publish packs for all 4 archetypes")
    dr.add_argument("--out")
    x = sub.add_parser("next", help="what to do now")
    x.add_argument("project", nargs="?")
    t = sub.add_parser("template", help="print or write a starting plan or edit.json")
    t.add_argument("kind", choices=("plan", "edit", "script"))
    t.add_argument("scene", nargs="?", help="scene name for a plan (line01, line02, ...)")
    t.add_argument("--length", type=int, help="plan length in ticks (default: from lines.json, else 100)")
    t.add_argument("--format", help="short or wide (default: the project's)")
    t.add_argument("--project", help="project folder (default: the current folder)")
    t.add_argument("--write", action="store_true", help="write it into the project instead of printing it")
    t.add_argument("--to", help="write it to this path inside the project (e.g. facts/fact01.json); implies --write")
    t.add_argument("--force", action="store_true", help="replace an existing file")
    for name in ("script", "voice", "check", "qa"):
        s = sub.add_parser(name)
        s.add_argument("project", nargs="?")
    for name in ("preview", "film"):
        s = sub.add_parser(name)
        s.add_argument("project", nargs="?")
        s.add_argument("scenes", nargs="*", help="only these scenes (default: all)")
        s.add_argument("--headless", action="store_true", help="Linux without a display: run in xvfb")
        s.add_argument("--verbose", action="store_true", help="print everything instead of the two-line progress display")
    e = sub.add_parser("edit")
    e.add_argument("project", nargs="?")
    e.add_argument("--check", action="store_true", help="validate without rendering")
    e.add_argument("--verbose", action="store_true", help="print everything instead of the two-line progress display")
    e.add_argument("--mc-dir", help="a Minecraft install to take the font and sounds from")
    for name in ("doctor", "stop", "status"):
        sub.add_parser(name)
    su = sub.add_parser("setup", help="install portable Minecraft + voice agent and save skill config")
    su.add_argument("--headless", dest="headless", action="store_true", default=None,
                    help="save headless mode (xvfb on Linux) as default")
    su.add_argument("--no-headless", dest="headless", action="store_false",
                    help="use normal desktop window by default")
    su.add_argument("--no-shaders", action="store_true", help="skip downloading Iris/Sodium/shaders")
    su.add_argument("--whisper", action="store_true", help="also download Whisper for offline word timings")
    su.add_argument("--tts", help="voice agent provider (edge, kokoro, piper, elevenlabs, openai, qwen3, custom, file, none)")
    su.add_argument("--voice", help="default voice ID for the chosen TTS provider")
    su.add_argument("--api-key", help="API key for cloud TTS provider (stored in user tts.json, not skill config)")
    su.add_argument("--base-url", help="base URL for OpenAI-compatible / Qwen3 / custom TTS server")
    su.add_argument("--mc-dir", help="existing Minecraft dir for fonts/sounds")
    su.add_argument("--projects-dir", help="default parent folder for new video projects")
    cf = sub.add_parser("config", help="view or update skill configuration (headless, voice agent, paths)")
    cf.add_argument("--show", action="store_true", help="print current configuration")
    cf.add_argument("--headless", dest="headless", action="store_true", default=None,
                    help="enable headless mode by default")
    cf.add_argument("--no-headless", dest="headless", action="store_false", help="disable default headless mode")
    cf.add_argument("--shaders", dest="shaders", action="store_true", default=None, help="enable shaders by default")
    cf.add_argument("--no-shaders", dest="shaders", action="store_false", help="disable shaders by default")
    cf.add_argument("--tts", help="set default voice agent provider")
    cf.add_argument("--voice", help="set default voice ID")
    cf.add_argument("--api-key", help="save API key to user tts.json")
    cf.add_argument("--base-url", help="save base URL for TTS provider")
    cf.add_argument("--mc-dir", help="default Minecraft install dir for fonts/sounds")
    cf.add_argument("--projects-dir", help="default parent folder for new video projects")
    cf.add_argument("--reset", action="store_true", help="remove skill config.json")
    cf.add_argument("--archetype", choices=list(retention.ARCHETYPES), help="default archetype")
    cf.add_argument("--catalyst", choices=list(retention.CATALYSTS), help="default comment catalyst")
    cf.add_argument("--bgm", help="auto (generated loop), none, or an audio file")
    cf.add_argument("--signature-gag", choices=("on", "off"), help="the unspoken brand block palette")
    cf.add_argument("--gag-name", help="name of the gag (never to be said in a script)")
    return ap


def main(argv: Optional[list[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("doctor", "stop", "status"):
        return passthrough("scene.py", argv[0], argv[1:])
    if argv and argv[0] == "update":
        import update
        return update.main(argv[1:])
    ap = build_parser()
    if argv and argv[0] == "setup":
        a, extra = ap.parse_known_args(argv)
        return cmd_setup(a, extra)
    if argv and argv[0] == "voice":   # everything but the project goes to tts.py speak (e.g. --voice, --speed)
        rest = argv[1:]
        project = None
        if rest and not rest[0].startswith("-") and (Path(rest[0]).expanduser() / "project.json").is_file():
            project, rest = rest[0], rest[1:]
        return cmd_voice(argparse.Namespace(project=project), rest)
    a = ap.parse_args(argv)
    if a.cmd in ("preview", "film") and a.project and not (Path(a.project) / "project.json").exists() \
            and (Path.cwd() / "project.json").exists():
        a.scenes, a.project = [a.project] + list(a.scenes), None   # `film line02` inside a project folder
    handlers = {"new": cmd_new, "next": cmd_next, "template": cmd_template, "script": cmd_script, "check": cmd_check,
                "preview": cmd_preview, "film": cmd_film, "edit": cmd_edit, "qa": cmd_qa, "config": cmd_config,
                "storyboard": cmd_storyboard, "publish": cmd_publish, "audit": cmd_audit, "dryrun": cmd_dryrun}
    return handlers[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
