"""Shortens the pauses in a voice-over without touching speech.
usage: python tighten_pauses.py <in.wav> <words.json> <out.wav> [--target 0.36] [--retention [--wpm 165]]
--retention caps every pause instead (0.18 s inside a sentence, 0.30 s after one), then changes the speed (not the
pitch, 15 % at most) toward --wpm words a minute, measured with the pauses already cut. --wpm 0 leaves the speed.
For every gap between words it finds the truly silent stretch (by level), and removes part of it from the middle so
the typical pause matches the target. At least 70 ms of silence is kept on each side of a cut, and cuts are
cross-faded over 8 ms. Run align.py again on the result."""
import sys, json, subprocess, wave
import numpy as np, imageio_ffmpeg

args = sys.argv[1:]; target = 0.36
if "--target" in args: i = args.index("--target"); target = float(args[i + 1]); del args[i:i + 2]
wpm = 165.0
if "--wpm" in args: i = args.index("--wpm"); wpm = float(args[i + 1]); del args[i:i + 2]
retention = "--retention" in args
if retention: args.remove("--retention")
src, wj, out = args
sr = 48000
raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", src, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"], capture_output=True, check=True).stdout
a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
words = json.load(open(wj, encoding="utf-8"))["words"]
gaps = [(words[i]["end"], words[i + 1]["t"]) for i in range(len(words) - 1)]
med = float(np.median([b - c for c, b in gaps if b - c >= 0.15]))
scale = min(1.0, target / med)
hop = sr // 200   # 5 ms

def quiet_blocks(x):
    n = len(x) // hop
    return 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1)) + 1e-9) < -50

def shorten(a, gaps):
    """(the audio with the pauses shortened, the cuts made)"""
    a = a.copy()
    quiet = quiet_blocks(a); n = len(quiet)
    cuts, margin, fade = [], int(0.07 * sr), int(0.008 * sr)
    for gi, (end, start) in enumerate(gaps):
        if start - end < 0.15: continue
        limit = (0.30 if words[gi]["w"].rstrip("\"')\u201d")[-1:] in ".?!\u2026" else 0.18) if retention else None
        lo, hi = max(0, int((end - 0.15) * 200)), min(n, int((start + 0.15) * 200))
        best, run = (0, 0), None           # longest silent run around the gap
        for k in range(lo, hi + 1):
            q = k < hi and quiet[k]
            if q and run is None: run = k
            if not q and run is not None:
                if k - run > best[1] - best[0]: best = (run, k)
                run = None
        s0, s1 = best[0] * hop, best[1] * hop; sil = (s1 - s0) / sr
        remove = min(sil - limit if retention else sil * (1 - scale), sil - 2 * margin / sr)
        if remove < 0.03: continue
        mid = (s0 + s1) // 2; r = int(remove * sr)
        cuts.append((mid - r // 2, mid - r // 2 + r))
    pieces, pos = [], 0
    for c0, c1 in cuts:
        seg = a[pos:c0].copy(); seg[-fade:] *= np.linspace(1, 0, fade); pieces.append(seg)
        pos = c1
        a[pos:pos + fade] *= np.linspace(0, 1, fade)
    pieces.append(a[pos:])
    return np.concatenate(pieces), cuts

before = len(a) / sr
o, cuts = shorten(a, gaps)
tempo = 1.0
if retention and wpm > 0 and len(words) >= 20:
    silent = quiet_blocks(o)
    loud = np.nonzero(~silent)[0]
    total = (loud[-1] - loud[0] + 1) * hop / sr
    runs = np.diff(np.flatnonzero(np.diff(np.r_[0, silent[loud[0]:loud[-1] + 1].astype(int), 0])).reshape(-1, 2))
    pause = float(runs[runs >= 20].sum()) * hop / sr          # silences of 0.1 s or more: they keep their length
    now = len(words) / total * 60
    tempo = max(0.85, min(1.15, (total - pause) / max(0.1, len(words) * 60 / wpm - pause)))
    if abs(tempo - 1) > 0.02:                      # change the speed first, so the pauses still end up at their caps
        pcm = (np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes()
        raw = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-",
                              "-af", f"atempo={tempo:.4f}", "-f", "s16le", "-"], input=pcm, capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        o, cuts = shorten(a, [(end / tempo, start / tempo) for end, start in gaps])
        loud = np.nonzero(~quiet_blocks(o))[0]
        print(f"paced: {now:.0f} -> {len(words) / ((loud[-1] - loud[0] + 1) * hop / sr) * 60:.0f} words/min (speed x{tempo:.3f})")
    else:
        tempo = 1.0
if not cuts: print("no pause over the limit")
w = wave.open(out, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(o, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
how = "capped at 0.18 / 0.30 s" if retention else f"scaled by {scale:.2f}"
print(f"typical pause was {med:.2f} s, {how}; {len(cuts)} pauses shortened, {sum(c1 - c0 for c0, c1 in cuts) / sr:.1f} s removed; {before:.1f} s -> {len(o) / sr:.1f} s")
if cuts: print(f"loudest sample inside any removed stretch: {max(20 * np.log10(np.abs(a[c0:c1]).max() + 1e-9) for c0, c1 in cuts):.1f} dBFS (speech is about -20)")
