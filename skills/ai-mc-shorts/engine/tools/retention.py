"""Retention rules for Shorts: archetypes, the 6-beat skeleton, the script linter, brand signature, lighting.
Standard library only, Python 3.9+.

A script is plain text with exactly 6 blank-line separated paragraphs, one per beat, in BEATS order. Blank lines are
ignored by the voice and the editor, so the structure costs nothing downstream.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Optional

import outro

SKILL_ROOT = Path(__file__).resolve().parents[2]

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
        "label": "One exploit, packed tight",
        "beats": {
            "hook": "the exploit's payoff as a number, or what players get wrong about it",
            "proof": "the mechanic with exact numbers, or the normal way against the exploit side by side",
            "reset": "a free upgrade that beats what was just shown",
            "progression": "build it up: each fix creates the next problem (yes, but...)",
            "payoff": "the exploit running at full speed",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "update_news": {
        "label": "A verified change in a named version",
        "beats": {
            "hook": "what changed, with the number that makes it matter (name the version only after it is verified)",
            "proof": "before against after",
            "reset": "the second change nobody is talking about",
            "progression": "what it breaks and what it makes possible, one catch at a time",
            "payoff": "the new thing paying off on screen",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "two_in_one_hack": {
        "label": "One build, two payoffs",
        "beats": {
            "hook": "one build that does two jobs, with a number",
            "proof": "job one, proven",
            "reset": "job two, which the viewer did not see coming",
            "progression": "the catches that stop both jobs working at once, and each fix",
            "payoff": "both jobs running together",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
    "iterative_discovery": {
        "label": "Attempt, fail, improve",
        "beats": {
            "hook": "the final result as a number",
            "proof": "version one and what it really yields",
            "reset": "the discovery that changes the design",
            "progression": "version two, three, four: each one fails for a new reason",
            "payoff": "the final version at full speed",
            "closer": "one flat sentence, then the comment catalyst",
        },
    },
}

CATALYSTS = {
    "edition_reveal": "the last line reveals which edition it works on (verify it first): name Java or Bedrock",
    "deliberate_omission": "a flat, true last line; the left-out answer (left-out.json) does the comment work",
    "understated_claim": "a very flat understatement of a big result, with no exclamation",
}
DEFAULT_CATALYST = "understated_claim"

DEFAULT_GAG_PALETTE = {"stone": "smooth_quartz", "smooth_stone": "smooth_quartz", "stone_bricks": "quartz_bricks",
                       "cobblestone": "polished_blackstone_bricks", "cobbled_deepslate": "polished_blackstone_bricks"}

DEFAULTS: dict[str, Any] = {
    "archetype": "exploit_compact",
    "comment_catalyst": DEFAULT_CATALYST,
    "leave_one_out": True,  # one obvious answer stays unsaid (references/left-out.md)
    "signature_gag": {"enabled": False, "name": "quartz standard", "palette": DEFAULT_GAG_PALETTE, "banned_words": []},
    "bgm": "auto",          # "auto" (generated lo-fi loop), "none", or a path to your own audio file
    "bgm_lufs": -22.0,
    "wpm": WPM,
}


def load_config(path: Optional[Path] = None, overrides: Optional[dict] = None) -> dict[str, Any]:
    """DEFAULTS <- the skill's config.json "retention" block <- overrides (a project's settings)."""
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        data = json.loads(Path(path or SKILL_ROOT / "config.json").read_text(encoding="utf-8"))
        saved = data.get("retention") or {}
    except (OSError, ValueError, AttributeError):
        saved = {}
    for layer in (saved, overrides or {}):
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
    """Every rule, no changes made. The fixed outro line is not judged."""
    text = outro.strip(text)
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

    if catalyst == "edition_reveal" and not re.search(r"\b(java|bedrock)\b", paras[-1], re.I):
        out.append(_issue("FAIL", "catalyst", "edition_reveal needs the closer to name Java or Bedrock",
                          "end on the edition it works on, after verifying it"))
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
    text = outro.strip(text)    # a script an older version ended on the old outro line: it is not judged, and not kept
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
    rows.append("Left-out answer (left-out.json, written first): never say, show or hint at it, and never write only, "
                "best, fastest, safest, easiest, nothing else or every time.")
    if fails:
        rows.append("Rewrite to fix:")
        rows += [f"  - {i['msg']}: {i['fix']}" for i in fails]
    return "\n".join(rows)


# ------------------------------------------------------------------ brand signature and lighting (scene plans)
def apply_signature_gag(plan: dict, gag: Optional[dict]) -> bool:
    """Swap filler blocks in the plan's "set" for the brand palette. "setup" commands are left alone, since they can
    matter to the mechanic. A plan opts out with "signature_gag": false. True if changed."""
    if not gag or not gag.get("enabled") or plan.get("signature_gag") is False:
        return False
    palette = gag.get("palette") or {}
    changed = False

    def swap(node: Any) -> Any:
        nonlocal changed
        if isinstance(node, dict):
            return {k: swap(v) for k, v in node.items()}
        if isinstance(node, list):
            return [swap(v) for v in node]
        if isinstance(node, str):
            key = node[10:] if node.startswith("minecraft:") else node
            if key in palette:
                changed = True
                return palette[key]
        return node

    if "set" in plan:
        plan["set"] = swap(plan["set"])
    return changed


def apply_lighting(plan: dict) -> bool:
    """Bright by default: export at noon unless the plan picks a time or runs a timelapse; "lighting": "lit" (the
    default in the Nether and End) adds invisible light blocks; "lighting": "natural" leaves the plan alone."""
    mode = plan.get("lighting")
    if mode == "natural":
        return False
    changed = False
    blob = json.dumps([plan.get("events"), plan.get("setup")])
    export = plan.get("export") if isinstance(plan.get("export"), dict) else {}
    if "timeOfDay" not in export and "!timelapse" not in blob:
        plan["export"] = {**export, "timeOfDay": 6000}
        changed = True
    dimension = (plan.get("stage") or {}).get("dimension")
    if mode == "lit" or (mode is None and dimension in ("nether", "end")):
        cmd = "fill ~-12 ~4 ~-12 ~12 ~4 ~12 light[level=15] replace air"
        setup = list(plan.get("setup") or [])
        if cmd not in setup:
            plan["setup"] = setup + [cmd]
            changed = True
    return changed
