"""The left-out answer: a retention Short says only true things and leaves one obvious answer unsaid, so viewers
type it in the comments. The full rule is in references/left-out.md; this file enforces it.

  python3 engine/tools/leftout.py <project folder>
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Iterator

FILE = "left-out.json"
PARTS = ("record", "script", "plans", "edit", "pack")
KNOWN_FROM = ("first_days", "famous")
EXAMPLE = {"question": "How can you survive a long fall?",
           "casual_answers": ["water bucket", "hay bale", "slime block"],
           "left_out": "water bucket", "also_called": ["water buckets", "bucket of water", "mlg"],
           "comment": "use a water bucket", "known_from": "first_days"}

# "This is the only way", "X is the best": false, or close to it, whenever anything is left unsaid. Never allowed.
CLAIMS = re.compile(r"\b(" + "|".join([
    r"only", r"best", r"fastest", r"safest", r"easiest", r"cheapest", r"perfect way", r"the ultimate", r"number one",
    r"guaranteed", r"nothing else", r"no other", r"none other", r"no way (?:to|but|around)", r"the sole",
    r"one and only", r"(?:the|just) one (?:way|trick|method|thing you)", r"single (?:way|thing)", r"this is the way",
    r"every time", r"always works", r"never fails", r"impossible", r"can(?:not|'t) be (?:beaten|stopped|done)",
    r"nothing (?:can|will|beats|stops|works)", r"all you (?:need|can)", r"beats everything",
    r"better than (?:anything|everything)", r"(?:can't|cannot) [\w ]{1,30}? without",
    r"there(?: is|'s| are) (?:one|two|three|four|five|six|\d+) (?:ways?|things?)",
]) + r")\b", re.I)
# true sometimes: printed for the writer to check, never blocking
CHECK_WORDS = re.compile(r"\b(never|always|every|all|anything|nothing|no one|nobody|can't|cannot|must|have to|rarest|"
                         r"hardest|strongest|biggest|smallest|largest|highest)\b", re.I)
# mentioning or hinting that something is missing
HINTS = re.compile(r"\b(did i miss|i (?:didn't|did not|haven't) (?:mention|say|include|cover)|i (?:left|skipped)\b|"
                   r"let me know|in the comments|one more (?:way|thing)|there(?:'s| is) another|or is it|"
                   r"you (?:already )?know the (?:other|last)|can you (?:guess|name)|(?:except|all but) one)\b", re.I)
# a left-out answer that needs a number or a technical word is too small for most viewers to know
TECHNICAL = re.compile(r"\d|\b(ticks?|commands?|nbt|game ?rule|version|snapshot|update|data value|percent|chance|seed|"
                       r"rng|quasi|sub ?tick|hitbox|spawn weight|random tick)\b", re.I)
SHOWN_KEYS = {"text", "label", "title", "lines"}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[_:\-/]+", " ", str(text).lower())).strip()


def _named(term: str, text: str) -> bool:
    return bool(re.search(rf"(?<![a-z]){re.escape(_norm(term))}(?:e?s)?(?![a-z])", _norm(text)))


def _strings(node: Any, key: str = "") -> Iterator[tuple[str, str]]:
    """(key it sits under, text) for every string in a JSON document, dictionary keys included."""
    if isinstance(node, dict):
        for k, v in node.items():
            yield "", str(k)
            yield from _strings(v, str(k))
    elif isinstance(node, list):
        for v in node:
            yield from _strings(v, key)
    elif isinstance(node, str):
        yield key, node


def _read(path: Path) -> list[tuple[str, str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    if path.suffix != ".json":
        return [("text", text)]
    try:
        return list(_strings(json.loads(text)))
    except ValueError:
        return [("", text)]


def load(folder: Path) -> dict:
    try:
        data = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def check_record(folder: Path) -> list[str]:
    if not (Path(folder) / FILE).exists():
        return [f"write {FILE} BEFORE the script (references/left-out.md). Shape:\n{json.dumps(EXAMPLE, indent=1)}"]
    rec = load(folder)
    if not rec:
        return [f"{FILE} is not valid JSON"]
    out = []
    answers = [_norm(a) for a in rec.get("casual_answers") or [] if str(a).strip()]
    left, comment = _norm(rec.get("left_out") or ""), str(rec.get("comment") or "").strip()
    others = [str(a) for a in rec.get("also_called") or [] if str(a).strip()]
    if not str(rec.get("question") or "").strip():
        out.append('"question" is empty: the one plain question this video answers')
    if len(set(answers)) < 3:
        out.append('"casual_answers" needs 3 or more: what a casual player would shout back, first thought first')
    if not left or left not in answers[:2]:
        out.append('"left_out" must be the 1st or 2nd of "casual_answers". Leaving out anything further down is too '
                   'obscure: most viewers would not know it')
    if len(left.split()) > 3 or TECHNICAL.search(left) or TECHNICAL.search(comment):
        out.append('"left_out" must be a thing with a plain name (item, block, mob, action), 1-3 words, with no '
                   'numbers or technical terms')
    if not others:
        out.append('"also_called" needs the other names for the left-out thing (plural, nickname, item id)')
    if not 1 <= len(comment.split()) <= 6 or not any(_named(t, comment) for t in [left, *others] if t):
        out.append('"comment" is what a viewer would type: 6 words or fewer, naming the left-out thing')
    if rec.get("known_from") not in KNOWN_FROM:
        out.append('"known_from" must be "first_days" (every new player meets it) or "famous" (seen in countless '
                   'clips). If neither is true, pick a more obvious answer')
    return out


def _claims(where: str, text: str) -> list[str]:
    return [f'{where} says "{m.group(0)}": never claim anything is the only one or beats everything, it spreads wrong '
            f'information. State the plain fact without it' for m in CLAIMS.finditer(text)]


def warnings(folder: Path) -> list[str]:
    """WARN lines for words in the script that may overstate: the writer checks each one."""
    left = str(load(folder).get("left_out") or "the left-out thing")
    words = dict.fromkeys(m.group(0).lower() for _k, s in _read(Path(folder) / "script.txt")
                          for m in CHECK_WORDS.finditer(s))
    return [f'WARN left-out: the script says "{w}": keep it only if that sentence is still true for someone who '
            f'thinks of "{left}"' for w in words]


def check(folder: Path, parts: tuple = PARTS) -> list[str]:
    """FAIL lines for the given parts of a project (an empty list means it passes)."""
    folder = Path(folder)
    out = check_record(folder) if "record" in parts else []
    rec = load(folder)
    terms = [t for t in [rec.get("left_out"), *(rec.get("also_called") or [])] if str(t or "").strip()]
    files = {"script": [folder / "script.txt"], "plans": sorted((folder / "plans").glob("*.json")),
             "edit": [folder / "storyboard.json", folder / "edit.json"],
             "pack": [folder / "publish_pack.json", folder / "9-upload.md"]}
    for part, paths in files.items():
        if part not in parts:
            continue
        for path in paths:
            strings = _read(path)
            name = path.relative_to(folder)
            for term in terms:
                if any(_named(term, s) for _k, s in strings):
                    out.append(f'{name} names or shows the left-out "{term}": take it out of the words and the picture')
                    break
            said = [s for k, s in strings if part in ("script", "pack") or k in SHOWN_KEYS]
            for s in said:
                out += _claims(str(name), s)
                if part in ("script", "pack") and terms:
                    out += [f'{name} hints that something is missing ("{m.group(0)}"): never mention it'
                            for m in HINTS.finditer(s)]
    return [f"FAIL left-out: {m}" for m in dict.fromkeys(out)]


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print(__doc__)
        return 2
    issues = check(Path(args[0]))
    print("\n".join(issues) if issues else "left-out: OK")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
