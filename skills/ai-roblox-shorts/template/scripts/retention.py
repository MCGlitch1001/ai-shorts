#!/usr/bin/env python3
"""Retention format for blocky-avatar story shorts: archetypes, the 6-beat script linter, and the project checks.
Standard library only, Python 3.9+. A project uses this format when it holds projects/<name>/retention.json.

  python scripts/retention.py brief projects/<name>    what to write, beat by beat
  python scripts/retention.py lint  projects/<name>    check script.txt (mechanical fixes applied, original kept)
  python scripts/retention.py check projects/<name>    hook shot, pacing, overlays and signature (needs final.json)

A script is plain text with exactly 6 blank-line separated paragraphs, one per beat, in BEATS order.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

STUDIO = Path(__file__).resolve().parent.parent

WPM = 165
WPS = WPM / 60.0
WORDS_MIN, WORDS_MAX = 135, 175
SECONDS_TARGET = (55.0, 62.0)
SECONDS_HARD = (48.0, 65.0)
HOOK_MAX_WORDS = 16
HOOK_SOFT_WORDS = 8             # what fits inside 0:00-0:03 at 165 WPM
TURN_GAP_MAX_S = 10.0           # longest stretch of progression without a "but..." turn
RESET_WINDOW = (13.0, 34.0)     # where the mid-video reset may start

BEATS = ["hook", "proof", "reset", "progression", "payoff", "closer"]
# (window shown to the writer, longest the beat may run in seconds)
BEAT_INFO = {
    "hook": ("0:00-0:03", 6.0),
    "proof": ("0:03-0:16", 17.0),
    "reset": ("0:16-0:34", 14.0),
    "progression": ("0:22-0:50", 30.0),
    "payoff": ("0:50-0:57", 9.0),
    "closer": ("0:57-1:01", 6.0),
}

ARCHETYPES: dict[str, dict[str, Any]] = {
    "exploit_compact": {
        "label": "One loophole in the world's rule, packed tight",
        "beats": {
            "hook": "the rule or the payoff as a number, or what everyone gets wrong about it",
            "proof": "the rule, shown: the normal way against what the narrator noticed",
            "reset": "a second, free use of the loophole that beats the first",
            "progression": "each success creates the next problem (yes, but...)",
            "payoff": "the loophole running at full strength",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "update_news": {
        "label": "One morning the world's rule changes",
        "beats": {
            "hook": "what changed, with the number that makes it matter",
            "proof": "life before against life after",
            "reset": "the second change nobody noticed",
            "progression": "what it breaks and what it allows, one catch at a time",
            "payoff": "the narrator using the new rule",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "two_in_one_hack": {
        "label": "One trait, two payoffs",
        "beats": {
            "hook": "one odd habit that solves two problems, with a number",
            "proof": "the first problem, solved",
            "reset": "the second problem, which the viewer did not see coming",
            "progression": "the catches that stop both working at once, and each fix",
            "payoff": "both at once",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "iterative_discovery": {
        "label": "Attempt, fail, improve",
        "beats": {
            "hook": "the final result as a number",
            "proof": "the first attempt and what it really achieves",
            "reset": "the discovery that changes the plan",
            "progression": "attempts two, three, four: each fails for a new reason",
            "payoff": "the final attempt working",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
}

CATALYSTS = {
    "deliberate_omission": "leave one obvious question unanswered so viewers answer it; the story must still make sense",
    "understated_claim": "a very flat understatement of a huge result, with no exclamation",
}
DEFAULT_CATALYST = "understated_claim"

DEFAULTS: dict[str, Any] = {
    "archetype": "exploit_compact",
    "comment_catalyst": DEFAULT_CATALYST,
    # a running visual joke that is never said: put "signature": true on the vfx that show it (3 shots or more)
    "signature_gag": {"enabled": False, "name": "", "banned_words": []},
    "wpm": WPM,
}

OVERLAYS = ["hud_flash", "prohibited_badge", "graphic_diagram", "day_night_timelapse"]
WORLD_VISUALS = ("measure", "label", "props")
MAX_POPUPS, MIN_VISUAL_SHOTS = 3, 3
SHOT_AVG = (1.6, 2.2)
SHOT_MAX_STATIC = 3.2
SHOT_MAX_MOVING = 4.0
HOOK_KINDS = ["motion", "anomaly", "ui_payoff"]


def _read(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def load_config(project: Optional[Path] = None, studio: Path = STUDIO) -> dict[str, Any]:
    """DEFAULTS <- lab/config.json "retention" block <- the project's retention.json."""
    cfg = json.loads(json.dumps(DEFAULTS))
    layers = [(_read(studio / "lab" / "config.json") or {}).get("retention") or {}]
    if project:
        layers.append(_read(Path(project) / "retention.json") or {})
    for layer in layers:
        for key, val in layer.items():
            if val is None:
                continue
            if key == "signature_gag":
                cfg[key].update(val if isinstance(val, dict) else {"enabled": bool(val)})
            else:
                cfg[key] = val
    return cfg


# ------------------------------------------------------------------ text helpers
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9',.%-]*")
NUMBER_WORDS = (r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|"
                r"sixty|hundred|thousand|million|half|double|triple|twice")
NUMERIC_RE = re.compile(r"\d|\b(?:" + NUMBER_WORDS + r")\b", re.I)
CONTRARIAN_RE = re.compile(r"\b(never|nobody|no one|wrong|stop|don't|doesn't|isn't|can't|lie|myth|worst|useless|zero|"
                           r"impossible|instead|not|secretly|only|free|beats?|faster|broken|without)\b", re.I)
TURN_RE = re.compile(r"\b(but|except|until|unless|problem|catch|instead|however|then|so|yet|worse|better|wrong|now)\b", re.I)
RESET_RE = re.compile(r"\b(but|also|second|better|free|even|instead|except|real|plus|wait|then|now|actually|not)\b", re.I)
FILLER_RE = re.compile(r"\b(just|really|basically|literally|actually|very|simply)\s+", re.I)
BANNED_OPENERS = [
    r"if you(?:'ve)?(?: ever)? (?:want|wanted|need|have|ever)\b[^,.!?]*,?",
    r"did you know(?: that)?", r"hey(?: there)?(?: guys| everyone)?[,!]?", r"(?:hi|hello)(?: guys| everyone)?[,!]?",
    r"what's up[^,.!?]*[,!]?", r"welcome(?: back)?(?: to [^,.!?]*)?[,!]?", r"today(?:,| we(?:'re| are)? [^,.!?]*,)?",
    r"in this video[,]?", r"have you ever\b[^,.!?]*[,?]?", r"what if i told you(?: that)?", r"here(?:'s| is) how to",
    r"so[, ]", r"guys[,!]",
]
BANNED_RE = re.compile(r"^\s*(?:" + "|".join(BANNED_OPENERS) + r")\s*", re.I)


def words_of(text: str) -> list[str]:
    return WORD_RE.findall(text)


def split_beats(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n[ \t]*\n", text.strip()) if p.strip()]


def sentences(text: str) -> list[str]:
    out = []
    for line in text.splitlines():
        out += [s.strip() for s in re.split(r"(?<=[.!?])\s+", line.strip()) if s.strip()]
    return out


def clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{seconds % 60:04.1f}"


def gag_terms(gag: Optional[dict]) -> list[str]:
    """Words the script may never say when the visual running gag is on."""
    if not gag or not gag.get("enabled"):
        return []
    terms = [str(gag.get("name") or "")] + [str(b).replace("_", " ") for b in (gag.get("palette") or {}).values()]
    terms += [str(w) for w in gag.get("banned_words") or []]
    return sorted({t.lower().strip() for t in terms if t.strip()})


def _term_re(term: str):
    return re.compile(r"\b" + re.escape(term).replace(r"\ ", r"[\s-]+") + r"s?\b", re.I)


# ------------------------------------------------------------------ the linter
def _issue(level: str, code: str, msg: str, fix: str = "") -> dict[str, str]:
    return {"level": level, "code": code, "msg": msg, "fix": fix}


def check_script_text(text: str, catalyst: str = DEFAULT_CATALYST, gag: Optional[dict] = None,
                      wpm: float = WPM) -> list[dict[str, str]]:
    """Every rule, no changes made."""
    out: list[dict[str, str]] = []
    paras = split_beats(text)
    wps = wpm / 60.0
    total = len(words_of(text))
    secs = total / wps
    if total < WORDS_MIN or total > WORDS_MAX:
        out.append(_issue("FAIL", "word_count", f"{total} words; needs {WORDS_MIN}-{WORDS_MAX}",
                          "add a verified beat of proof or another catch" if total < WORDS_MIN
                          else "cut side facts and filler"))
    elif not SECONDS_TARGET[0] <= secs <= SECONDS_TARGET[1]:
        out.append(_issue("WARN", "duration", f"~{secs:.0f} s at {wpm:g} WPM; target {SECONDS_TARGET[0]:.0f}-"
                          f"{SECONDS_TARGET[1]:.0f} s", f"aim for {int(SECONDS_TARGET[0] * wps)}-"
                          f"{int(SECONDS_TARGET[1] * wps)} words"))

    first = sentences(text)[0] if text.strip() else ""
    m = BANNED_RE.match(first)
    if m:
        out.append(_issue("FAIL", "banned_opener", f'hook opens with "{m.group(0).strip()}"',
                          "open on the number or the contrarian claim"))
    hook_words = len(words_of(paras[0])) if paras else 0
    if hook_words > HOOK_MAX_WORDS:
        out.append(_issue("FAIL", "hook_length", f"hook is {hook_words} words (max {HOOK_MAX_WORDS})", "shorten it"))
    elif hook_words > HOOK_SOFT_WORDS:
        out.append(_issue("WARN", "hook_slow", f"hook is {hook_words} words, ~{hook_words / wps:.1f} s: it runs past "
                          "0:03", f"{HOOK_SOFT_WORDS} words or fewer lands in time"))
    if paras and not (NUMERIC_RE.search(paras[0]) or CONTRARIAN_RE.search(paras[0])):
        out.append(_issue("FAIL", "hook_weak", "hook has no number and no contrarian claim",
                          "lead with a number or a claim the viewer would argue with"))

    for i, s in enumerate(sentences(text), 1):
        for term in gag_terms(gag):
            if _term_re(term).search(s):
                out.append(_issue("FAIL", "gag_spoken", f'sentence {i} says "{term}": the signature gag is never '
                                  "mentioned out loud", "delete the mention"))

    if len(paras) != len(BEATS):
        out.append(_issue("FAIL", "beats", f"{len(paras)} paragraphs; needs exactly {len(BEATS)} (blank line between "
                          f"beats): {', '.join(BEATS)}", "no mid-video reset can be checked until the beats are split"))
        return out

    starts, t = [], 0.0
    for name, para in zip(BEATS, paras):
        length = len(words_of(para)) / wps
        starts.append(t)
        if length > BEAT_INFO[name][1]:
            out.append(_issue("FAIL", "beat_length", f"{name} runs ~{length:.1f} s (max {BEAT_INFO[name][1]:.0f} s)",
                              "cut it, or move material to a neighbouring beat"))
        t += length

    reset_at = starts[BEATS.index("reset")]
    reset = paras[BEATS.index("reset")]
    earlier = {w.lower().strip(".,") for p in paras[:2] for w in words_of(p)}
    fresh = {w.lower().strip(".,") for w in words_of(reset)} - earlier
    if not RESET_RE.search(reset) or len(fresh) < 5:
        out.append(_issue("FAIL", "reset_missing", "the reset beat has no second surprise (needs a turn such as "
                          "but/also/better/free and new information)", "add a zero-cost upgrade or a second payoff"))
    if not RESET_WINDOW[0] <= reset_at <= RESET_WINDOW[1]:
        out.append(_issue("FAIL", "reset_timing", f"reset starts at {clock(reset_at)}; it must land between "
                          f"{clock(RESET_WINDOW[0])} and {clock(RESET_WINDOW[1])}",
                          "lengthen the proof" if reset_at < RESET_WINDOW[0] else "shorten the hook or proof"))

    since = 0.0
    for s in sentences(paras[BEATS.index("progression")]):
        length = len(words_of(s)) / wps
        if TURN_RE.search(s):
            since = 0.0
        since += length
        if since > TURN_GAP_MAX_S:
            out.append(_issue("FAIL", "flat_walkthrough", f"over {TURN_GAP_MAX_S:.0f} s of progression without a turn, "
                              f'ending at "{s}"', 'break it with "but", "except", "until" and a new problem'))
            break

    if catalyst == "understated_claim" and "!" in paras[-1]:
        out.append(_issue("FAIL", "catalyst", "understated_claim closer has an exclamation mark", "make it flat"))
    return out


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def auto_revise(text: str, gag: Optional[dict] = None) -> tuple[str, list[str]]:
    """Safe mechanical fixes only. Nothing is ever invented: missing facts or beats are left to the writer."""
    changes: list[str] = []
    paras = split_beats(text)
    if not paras:
        return text, changes
    lines = paras[0].splitlines()
    while True:
        m = BANNED_RE.match(lines[0])
        rest = lines[0][m.end():].strip() if m else ""
        if not m or len(words_of(rest)) < 3:
            break
        lines[0] = _cap(rest)
        changes.append(f'removed the banned opener "{m.group(0).strip()}"')
    paras[0] = "\n".join(lines)

    terms = gag_terms(gag)
    for i, para in enumerate(paras):
        kept = []
        for s in sentences(para):
            hit = next((t for t in terms if _term_re(t).search(s)), None)
            if hit:
                changes.append(f'removed a sentence that said "{hit}"')
            else:
                kept.append(s)
        if kept:
            paras[i] = "\n".join(kept)

    over_hook = len(words_of(paras[0])) > HOOK_MAX_WORDS
    over_total = len(words_of("\n".join(paras))) > WORDS_MAX
    for i in range(len(paras)):
        if over_total or (i == 0 and over_hook):
            new, n = FILLER_RE.subn("", paras[i])
            if n:
                paras[i] = "\n".join(_cap(x.strip()) for x in new.splitlines())
                changes.append(f"cut {n} filler word(s) from paragraph {i + 1}")
    return "\n\n".join(paras) + "\n", changes


def lint_script(text: str, archetype: str = "exploit_compact", catalyst: str = DEFAULT_CATALYST,
                gag: Optional[dict] = None, wpm: float = WPM, revise: bool = True) -> dict[str, Any]:
    """Lint, auto-revise what can be fixed mechanically, lint again. Returns
    {ok, issues, revised, changes, brief}; brief tells the writer how to fix what is left."""
    if archetype not in ARCHETYPES:
        raise ValueError(f"unknown archetype {archetype!r}: use one of {', '.join(ARCHETYPES)}")
    if catalyst not in CATALYSTS:
        raise ValueError(f"unknown comment catalyst {catalyst!r}: use one of {', '.join(CATALYSTS)}")
    issues = check_script_text(text, catalyst, gag, wpm)
    revised, changes = text, []
    if revise and any(i["level"] == "FAIL" for i in issues):
        revised, changes = auto_revise(text, gag)
        if changes:
            issues = check_script_text(revised, catalyst, gag, wpm)
        else:
            revised = text
    fails = [i for i in issues if i["level"] == "FAIL"]
    return {"ok": not fails, "issues": issues, "revised": revised, "changes": changes,
            "brief": writing_brief(archetype, catalyst, fails) if fails else ""}


def writing_brief(archetype: str, catalyst: str = DEFAULT_CATALYST, fails: Optional[list] = None) -> str:
    a = ARCHETYPES[archetype]
    rows = [f"Archetype {archetype}: {a['label']}. {WORDS_MIN}-{WORDS_MAX} words, 6 paragraphs:"]
    rows += [f"  {k + 1}. {name} ({BEAT_INFO[name][0]}): {a['beats'][name]}" for k, name in enumerate(BEATS)]
    rows.append(f"Closer mode {catalyst}: {CATALYSTS[catalyst]}.")
    if fails:
        rows.append("Rewrite to fix:")
        rows += [f"  - {i['msg']}: {i['fix']}" for i in fails]
    return "\n".join(rows)


# ------------------------------------------------------------------ project checks
def shot_lengths(final: dict) -> list[tuple[float, bool]]:
    """(seconds, camera is static) for every shot of final.json."""
    fps = final["shots"].get("fps", 30)
    out = []
    for s in final["shots"]["shots"]:
        keys = s["camera"]["keys"]
        static = all(k["pos"] == keys[0]["pos"] and k["target"] == keys[0]["target"] for k in keys) \
            and not s["camera"].get("shake")
        out.append((s["frames"] / fps, static))
    return out


def check_overlay(ov: Any) -> list[str]:
    if not isinstance(ov, dict) or ov.get("kind") not in OVERLAYS:
        return [f"overlay kind must be one of {', '.join(OVERLAYS)}"]
    kind, errs = ov["kind"], []
    for key, low, high in (("dur", 0.1, 6), ("offset", 0, 30)):
        if key in ov and not (isinstance(ov[key], (int, float)) and low <= ov[key] <= high):
            errs.append(f"{kind}: {key} must be {low}-{high} seconds")
    if kind == "hud_flash" and not str(ov.get("text") or "").strip():
        errs.append("hud_flash needs text")
    if kind == "graphic_diagram":
        items, style = ov.get("items"), ov.get("style", "compare")
        if style not in ("compare", "flow"):
            errs.append('graphic_diagram style must be "compare" or "flow"')
        if not isinstance(items, list) or not 2 <= len(items) <= 4 \
                or not all(isinstance(i, dict) and str(i.get("label") or "").strip() for i in items):
            errs.append("graphic_diagram needs 2-4 items, each with a label")
        elif style == "compare" and not all(isinstance(i.get("value"), (int, float)) and i["value"] >= 0 for i in items):
            errs.append("graphic_diagram compare items need a value of 0 or more")
    return errs


def check_story(story: dict, final: dict, cfg: dict) -> list[dict[str, str]]:
    """The picture rules: a frame-0 hook shot, pacing, close and wide shots, overlays, the signature."""
    out: list[dict[str, str]] = []
    hook = story.get("frame_0_hook_shot")
    if not isinstance(hook, dict):
        out.append(_issue("FAIL", "hook_shot", "story.json needs frame_0_hook_shot: {kind, payoff_by_s, description}"))
    else:
        by = hook.get("payoff_by_s")
        if hook.get("kind") not in HOOK_KINDS:
            out.append(_issue("FAIL", "hook_shot", f"frame_0_hook_shot.kind must be one of {', '.join(HOOK_KINDS)}"))
        if not isinstance(by, (int, float)) or not 0 <= by <= 2.0:
            out.append(_issue("FAIL", "hook_shot", "frame_0_hook_shot.payoff_by_s must be 0-2 seconds"))
        if not str(hook.get("description") or "").strip():
            out.append(_issue("FAIL", "hook_shot", "frame_0_hook_shot.description is required"))

    shots = shot_lengths(final)
    lengths = [s for s, _ in shots]
    average = sum(lengths) / len(lengths)
    if not SHOT_AVG[0] - 0.05 <= average <= SHOT_AVG[1] + 0.05:
        out.append(_issue("FAIL", "pacing", f"average shot is {average:.2f} s (needs {SHOT_AVG[0]}-{SHOT_AVG[1]} s)"))
    for n, (length, static) in enumerate(shots, 1):
        cap = SHOT_MAX_STATIC if static else SHOT_MAX_MOVING
        if length > cap + 0.01:
            out.append(_issue("FAIL", "pacing", f"shot {n} runs {length:.1f} s (max {cap} s for a "
                              f"{'static' if static else 'moving'} shot)"))

    dist = []
    for s in final["shots"]["shots"]:
        k = s["camera"]["keys"]
        dist.append(min(sum((p - t) ** 2 for p, t in zip(x["pos"], x["target"])) ** 0.5 for x in (k[0], k[-1])))
    if not any(d < 8.5 for d in dist):
        out.append(_issue("FAIL", "variety", "no close-up (camera within 8.5 studs): alternate wide shots and close-ups"))
    if not any(d >= 16 for d in dist):
        out.append(_issue("FAIL", "variety", "no wide or aerial shot (camera 16 studs or more away)"))
    if "NIGHT" in str(final["shots"]["shots"][0].get("look", "")):
        out.append(_issue("WARN", "lighting", "the first shot uses a night look: open bright unless the story needs dark"))

    popups = built = 0
    for n, s in enumerate(story.get("shots", []), 1):
        for ov in s.get("overlays", []):
            out += [_issue("FAIL", "overlay", f"shot {n}: {m}") for m in check_overlay(ov)]
            kind = ov.get("kind") if isinstance(ov, dict) else None
            if kind == "graphic_diagram":
                out.append(_issue("FAIL", "graph", f"shot {n}: no flat graphs",
                                  "show it in the world: a measure, label or props effect"))
            popups += kind in ("hud_flash", "prohibited_badge")
        built += any(v.get("type") in WORLD_VISUALS for v in s.get("vfx", []))
    if popups > MAX_POPUPS:
        out.append(_issue("FAIL", "popups", f"{popups} screen pop-ups (hud_flash, prohibited_badge): {MAX_POPUPS} at most"))
    if built < MIN_VISUAL_SHOTS:
        out.append(_issue("FAIL", "visuals", f"only {built} shots build something in 3D; {MIN_VISUAL_SHOTS} at least",
                          'add "measure" (a line with its length), "label" or "props" to vfx'))

    if cfg["signature_gag"].get("enabled"):
        shown = sum(1 for s in story.get("shots", []) if any(v.get("signature") for v in s.get("vfx", [])))
        if shown < 3:
            out.append(_issue("FAIL", "signature", f'the signature gag is on but only {shown} shots show it: put '
                              '"signature": true on its vfx in at least 3 shots'))
    return out


def _show(issues: list[dict]) -> int:
    for i in issues:
        print(f"{i['level']} {i['code']}: {i['msg']}" + (f". {i['fix']}" if i.get("fix") else ""))
    fails = sum(i["level"] == "FAIL" for i in issues)
    print(f"{fails} FAIL, {len(issues) - fails} WARN")
    return 1 if fails else 0


def main(argv: Optional[list] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 2 or args[0] not in ("brief", "lint", "check"):
        print(__doc__)
        return 2
    cmd, project = args[0], Path(args[1])
    cfg = load_config(project)
    if cfg["archetype"] not in ARCHETYPES or cfg["comment_catalyst"] not in CATALYSTS:
        print(f"unknown archetype or catalyst: {cfg['archetype']}, {cfg['comment_catalyst']}")
        return 2
    if cmd == "brief":
        print(writing_brief(cfg["archetype"], cfg["comment_catalyst"]))
        return 0
    if cmd == "lint":
        path = project / "script.txt"
        text = path.read_text(encoding="utf-8")
        result = lint_script(text, cfg["archetype"], cfg["comment_catalyst"], cfg["signature_gag"], cfg["wpm"])
        if result["changes"]:
            (project / "script.orig.txt").write_text(text, encoding="utf-8")
            path.write_text(result["revised"], encoding="utf-8")
            for c in result["changes"]:
                print(f"auto-revised: {c}")
        status = _show(result["issues"])
        total = len(words_of(result["revised"]))
        print(f"{total} words, ~{total / (cfg['wpm'] / 60):.1f} s at {cfg['wpm']} WPM")
        if result["brief"]:
            print("\n" + result["brief"])
        return status
    story, final = _read(project / "story.json"), _read(project / "final.json")
    if not story or not final:
        print("FAIL missing: needs story.json and final.json (run scripts/build-video.ts first)")
        return 1
    return _show(check_story(story, final, cfg))


if __name__ == "__main__":
    sys.exit(main())
