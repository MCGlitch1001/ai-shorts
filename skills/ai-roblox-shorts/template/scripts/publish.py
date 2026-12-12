#!/usr/bin/env python3
"""publish_pack.json / .md: captions and titles that tease Act 1 (hook + proof) and never the reset or the twist.
Standard library only.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Optional

import retention

TITLE_MAX = 54                    # "under 55 characters"
STOP = set("a an and are as at be but by can does do for from get gets has have if in into is it its just like make "
           "more no not of on one only or so than that the their them then there they this to two up was way what when "
           "which with without you your now here also even still every all will would".split())
BASE_TAGS = ["roblox", "robloxstory", "robloxshorts"]
ARCHETYPE_TAGS = {"exploit_compact": "storytime", "update_news": "whatif",
                  "two_in_one_hack": "animatedstory", "iterative_discovery": "shortstory"}
PINNED = {
    "deliberate_omission": "what would you have done differently?",
    "understated_claim": "rate this from 1 to 10. be honest.",
}


def _keys(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w not in STOP and (len(w) > 2 or w.isdigit()):
            out.add(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


def spoiler_terms(script: str) -> set[str]:
    """Words that first appear after Act 1: saying any of them gives the rest away."""
    paras = retention.split_beats(script)
    if len(paras) < 3:
        return set()
    return _keys("\n".join(paras[2:])) - _keys("\n".join(paras[:2]))


def leaks(text: str, script: str) -> list[str]:
    return sorted(_keys(text.replace("#", " ")) & spoiler_terms(script))


def _fit(text: str, limit: int) -> str:
    text = text.strip().rstrip(".!")
    if len(text) <= limit:
        return text
    cut = text[:limit - 2].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "..."


def build(script: str, archetype: str, catalyst: str) -> dict[str, Any]:
    paras = retention.split_beats(script)
    if len(paras) < 3:
        raise ValueError("the script needs its beats (blank-line separated) before a publish pack")
    hook = " ".join(paras[0].split())
    proof = retention.sentences(paras[1])
    tease = [hook] + proof[:1]
    caption_body = " ".join(tease).lower().rstrip(".!") + "... watch to the end."
    if leaks(caption_body.replace("watch to the end", ""), script):
        caption_body = hook.lower().rstrip(".!") + "... watch to the end."
    tags = (BASE_TAGS + [ARCHETYPE_TAGS[archetype]])[:5]
    title = _fit(hook, TITLE_MAX)
    title = title[:1].upper() + title[1:]
    pinned = PINNED[catalyst]
    if leaks(pinned, script):
        pinned = "what would you try next?"
    return {
        "instagram": {"caption": caption_body, "hashtags": ["#" + t for t in tags]},
        "youtube": {"title": title, "pinned_comment": pinned},
        "archetype": archetype, "comment_catalyst": catalyst,
    }


def validate(pack: Any, script: str) -> list[str]:
    errs = []
    try:
        caption, tags = pack["instagram"]["caption"], pack["instagram"]["hashtags"]
        title, pinned = pack["youtube"]["title"], pack["youtube"]["pinned_comment"]
    except (KeyError, TypeError):
        return ["publish pack needs instagram.caption, instagram.hashtags, youtube.title, youtube.pinned_comment"]
    if caption != caption.lower():
        errs.append("the Instagram caption must be lowercase")
    if not 3 <= len(tags) <= 5 or not all(re.fullmatch(r"#[a-z0-9_]+", str(t)) for t in tags):
        errs.append("needs 3-5 lowercase hashtags")
    if not title.strip() or len(title) >= 55:
        errs.append("the YouTube title must be 1-54 characters")
    if not pinned.strip():
        errs.append("a pinned comment prompt is required")
    for name, text in (("caption", caption.replace("watch to the end", "")), ("title", title), ("pinned comment", pinned)):
        got = leaks(text, script)
        if got:
            errs.append(f"the {name} spoils the second act: {', '.join(got)}")
    return errs


def to_markdown(pack: dict) -> str:
    return (f"# Publish pack\n\n## Instagram / Reels caption\n{pack['instagram']['caption']}\n\n"
            f"{' '.join(pack['instagram']['hashtags'])}\n\n## YouTube Shorts title\n{pack['youtube']['title']}\n\n"
            f"## Pinned comment\n{pack['youtube']['pinned_comment']}\n")


def write(folder: Path, script: str, archetype: str, catalyst: str, pack: Optional[dict] = None) -> tuple[dict, list[str]]:
    pack = pack or build(script, archetype, catalyst)
    (folder / "publish_pack.json").write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
    (folder / "publish_pack.md").write_text(to_markdown(pack), encoding="utf-8")
    return pack, validate(pack, script)


def main(argv: Optional[list] = None) -> int:
    """python scripts/publish.py projects/<name> [--force]: make the pack, or re-check your edited one."""
    args = sys.argv[1:] if argv is None else argv
    paths = [a for a in args if not a.startswith("--")]
    if len(paths) != 1:
        print(main.__doc__)
        return 2
    folder = Path(paths[0])
    cfg = retention.load_config(folder)
    script = (folder / "script.txt").read_text(encoding="utf-8")
    saved = None
    if "--force" not in args and (folder / "publish_pack.json").exists():
        saved = json.loads((folder / "publish_pack.json").read_text(encoding="utf-8"))
    pack, errors = write(folder, script, cfg["archetype"], cfg["comment_catalyst"], saved)
    print(to_markdown(pack))
    for e in errors:
        print(f"FAIL {e}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
