#!/usr/bin/env python3
"""Has a Short already told this? Search YouTube for an idea in several phrasings at once and list the Shorts that
come back, biggest first, with their views. Then read what the big ones actually say.

  python3 scripts/yt_search.py "ancient debris" "netherite never exposed" "why you never see netherite in caves"
  python3 scripts/yt_search.py --say <url> [<url> ...]     # what a Short says (its captions), to see if it covers your fact

Uses yt-dlp (installed into the engine's own Python by `scene.py setup`). No browser, no account, no API key.
A title is not the topic: Shorts about the same fact often have titles that share no words with yours ("Mojang forgot
about ancient debris"), which is why you search several phrasings and read the captions of the big ones.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine" / "tools"))
try:
    import _pyenv
    _pyenv.reexec()   # run under the engine's own Python, where setup installed yt-dlp
except ImportError:
    pass
try:
    import yt_dlp
except ImportError:
    sys.exit("yt-dlp is missing: run `python3 engine/tools/scene.py setup` (it installs it into the engine's own Python)")


def views(n):
    if n is None:
        return "?"
    return f"{n / 1e6:.1f}M" if n >= 1e6 else f"{n / 1e3:.0f}K" if n >= 1e3 else str(n)


def search(queries, per, minecraft=True):
    seen = {}
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist", "skip_download": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        for q in queries:
            q2 = q if (not minecraft or "minecraft" in q.lower()) else f"minecraft {q}"
            try:
                res = ydl.extract_info(f"ytsearch{per}:{q2} #shorts", download=False)
            except Exception as e:
                print(f"  ({q2}: search failed: {e})", file=sys.stderr)
                continue
            for e in res.get("entries") or []:
                url, dur = e.get("url") or "", e.get("duration")
                if not ("/shorts/" in url or (dur is not None and dur <= 180)):
                    continue   # long videos are a different market
                vid = e.get("id")
                hit = seen.setdefault(vid, {"title": e.get("title"), "views": e.get("view_count"), "channel": e.get("channel") or e.get("uploader"),
                                            "url": f"https://www.youtube.com/shorts/{vid}", "queries": []})
                hit["queries"].append(q)
    # YouTube's search page sometimes leaves the view counts (and channel) out: ask each of those Shorts directly
    todo = [h for h in seen.values() if h["views"] is None]
    if todo:
        from concurrent.futures import ThreadPoolExecutor

        def fill(h):
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as y:
                    i = y.extract_info(h["url"], download=False, process=False)
                h["views"], h["channel"] = i.get("view_count"), h["channel"] or i.get("channel") or i.get("uploader")
            except Exception:
                pass
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(fill, todo))
    return sorted(seen.values(), key=lambda h: -(h["views"] or 0))


def captions(url):
    """The Short's words, from YouTube's own captions (auto-generated if that's all there is)."""
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "writesubtitles": True, "writeautomaticsub": True,
            "subtitleslangs": ["en", "en-orig", "en-US"]}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
        tracks = {**(info.get("automatic_captions") or {}), **(info.get("subtitles") or {})}
        for lang in ("en", "en-orig", "en-US"):
            for t in tracks.get(lang, []):
                if t.get("ext") == "json3":
                    data = ydl.urlopen(t["url"]).read().decode("utf-8", "replace")
                    import json
                    words = [s.get("utf8", "") for ev in json.loads(data).get("events", []) for s in ev.get("segs") or []]
                    return info, re.sub(r"\s+", " ", "".join(words)).strip()
        return info, (info.get("description") or "").strip() or "(no captions)"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("queries", nargs="*", help="several phrasings of the same idea (the item, the fact, the myth, a clickbait title)")
    ap.add_argument("--per", type=int, default=15, help="results per phrasing (default 15)")
    ap.add_argument("--top", type=int, default=15, help="how many Shorts to list (default 15)")
    ap.add_argument("--say", nargs="+", metavar="URL", help="print what these Shorts say instead of searching")
    ap.add_argument("--raw", action="store_true", help="don't add 'minecraft' to queries that lack it")
    a = ap.parse_args()
    if a.say:
        for url in a.say:
            info, text = captions(url)
            print(f"\n{info.get('title')}  ({views(info.get('view_count'))} views, {info.get('channel')})\n{url}\n{text}")
        return
    if not a.queries:
        ap.error("give at least one phrasing")
    hits = search(a.queries, a.per, not a.raw)
    print(f"{len(hits)} Shorts from {len(a.queries)} phrasings, biggest first:")
    for h in hits[:a.top]:
        print(f"  {views(h['views']):>6}  {h['title']}  [{h['channel']}]  {h['url']}")
    big = [h for h in hits if (h["views"] or 0) >= 500_000][:5]
    if big:
        print("\nRead what the big ones say before you call the idea new:\n  python3 scripts/yt_search.py --say " + " ".join(h["url"] for h in big))


if __name__ == "__main__":
    main()
