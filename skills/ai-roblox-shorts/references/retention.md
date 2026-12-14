# Retention format

The default for a **new** video: a 55-62 s story built to hold a short-form viewer. It is switched on by one file,
`projects/<name>/retention.json`. A project without it uses the classic measured style (about 2 minutes, one word at
71 %), which is what to use when the user asks for a long world story or a time-travel comedy, and what existing
projects keep. `lab/lessons.md` still overrides anything here.

Where this file disagrees with `script-rules.md`, `story-format.md` or `SKILL.md`, this file wins for retention
projects. The stages and approval gates are the same.

## The project file
Create it in stage 2, next to `script.txt`:
```json
{ "archetype": "exploit_compact", "comment_catalyst": "understated_claim" }
```
Studio-wide defaults (archetype, catalyst, pace, signature) live in `lab/config.json` under `"retention"`.

| archetype | The story is | Reset (the second surprise) |
|---|---|---|
| `exploit_compact` | one loophole in the world's rule | a second, free use that beats the first |
| `update_news` | one morning the rule changes | a second change nobody noticed |
| `two_in_one_hack` | one odd habit solves two problems | the second problem, unannounced |
| `iterative_discovery` | attempt, fail, improve | the discovery that changes the plan |

Comment catalysts: `understated_claim` (the last line flatly understates a huge result, no exclamation) or
`deliberate_omission` (one obvious question left open for viewers; the story must still make sense).

Four original examples are in the skill's `references/examples/`. They show the shape; never reuse their stories.

## Stage 2: script
135-175 words in 6 paragraphs (a blank line between beats), about 165 words a minute.

| Beat | When | What it does | Longest |
|---|---|---|---|
| hook | 0:00-0:03 | a number or a contrarian claim; 16 words at most, 8 or fewer lands in time | 6 s |
| proof | 0:03-0:16 | the rule, shown side by side | 17 s |
| reset | 0:16-0:34 | a second surprise; never give the whole story away before it | 14 s |
| progression | 0:22-0:50 | "yes, but..." loops; no 10 s stretch without a turn | 30 s |
| payoff | 0:50-0:57 | the thing happening | 9 s |
| closer | 0:57-1:01 | one flat line with the catalyst | 6 s |

```
.venv/bin/python scripts/retention.py brief projects/<name>       # what each beat should do
.venv/bin/python scripts/retention.py lint projects/<name>        # fixes banned openers and filler; original kept
.venv/bin/python scripts/script_check.py projects/<name>/script.txt   # the same rules plus the copy and name checks
```
The linter never invents anything: rewrite whatever still says FAIL.

## Stage 3: voice
Calm and authoritative, 165 words a minute, tight gaps (0.18 s inside a sentence, 0.30 s after one).
`tighten_pauses.py --retention` does both: it cuts the gaps, then brings the pace to 165 (`--wpm` changes it).
```
.venv/bin/python scripts/tts.py speak projects/<name>/script.txt projects/<name>/audio/narration.wav --retention
.venv/bin/python scripts/align.py projects/<name>/audio/narration.wav projects/<name>/script.txt projects/<name>/words.json
.venv/bin/python scripts/tighten_pauses.py projects/<name>/audio/narration.wav projects/<name>/words.json projects/<name>/audio/tight.wav --retention
.venv/bin/python scripts/align.py projects/<name>/audio/tight.wav projects/<name>/script.txt projects/<name>/words.json
.venv/bin/python scripts/voice_check.py projects/<name>/audio/tight.wav projects/<name>/words.json --retention
```
Keep the original recording; use `tight.wav` from here on.

## Stages 5 and 6: story.json
Everything in `story-format.md`, plus:

- **`frame_0_hook_shot`** (top level, required): `{ "kind": "motion" | "anomaly" | "ui_payoff", "payoff_by_s": 0.5,
  "description": "what is huge or moving on frame 0" }`. Open bright unless the story needs night.
- **Pacing:** average shot 1.6-2.2 s. A locked camera holds 3.2 s at most, a moving one 4.0 s.
- **Variety:** alternate wide shots (camera 16 studs or more) and close-ups (within 8.5 studs).
- **Overlays** on a shot, `"overlays": [...]`, each with optional `offset` and `dur` in seconds:

| kind | Fields |
|---|---|
| `hud_flash` | `text` |
| `prohibited_badge` | `label`, `x`, `y`, `radius` |
| `day_night_timelapse` | `days` |

  A sped-up cutaway is just a shot: give it fast movement.
  Overlays are accents: 3 `hud_flash`/`prohibited_badge` at most in a video.
- **Show it in 3D, never as a graph:** a distance, a number, a comparison or a day is something standing in the world
  (`catalogue.md`, effects): `measure` for lines, `label` for numbers and names, `props` for stacks and objects. At
  least 3 shots need one; `graphic_diagram` fails the check.
- **Signature gag** (off by default): `"signature_gag": {"enabled": true, "name": "...", "banned_words": [...]}` in
  `lab/config.json`. One odd thing that turns up in scene after scene (a `props` effect in the same unusual colour,
  say). Put `"signature": true` on those effects, in 3 shots or more. **Never say it, caption it or title it**; the
  linter rejects the words.

Captions are the same as in every other video. Automatic: `build-video.ts` adds a library sound where each beat starts,
and a 6-frame tail in place of the silent hold.
`pipeline.ts ... check` then runs `retention.py check`; fix every FAIL.

Mix with the voice at -14 LUFS and a lo-fi loop at -22 LUFS (`--music <file>` for your own track, only one you have
the rights to; `--music none` for none):
```
.venv/bin/python scripts/mix_audio.py projects/<name>/audio/tight.wav projects/<name>/words.json public/audio/<name>.wav --sounds projects/<name>/sounds.json --sfx-dir sfx --retention
```

## Stages 7 and 8: render, audit, publish
`pipeline.ts ... render` audits the MP4 (48-65 s, average shot 2.4 s or less with nothing over 4 s uncut, -14 LUFS,
no silence over 0.5 s; safe-zone frames to look at). To run it again:
```
.venv/bin/python scripts/qa_audit.py out/<name>.mp4 --final projects/<name>/final.json
.venv/bin/python scripts/publish.py projects/<name>
```
Look at `out/<name>_safezone.png`. `publish.py` writes `publish_pack.json` and `.md`: a lowercase Instagram caption
that teases Act 1 only, 3-5 hashtags, a YouTube title under 55 characters and a pinned comment. Edit the wording if
you like and run it again to re-check (`--force` regenerates).

`qa_score.py` measures likeness to the classic target video, so its number is not a quality score for this format.

## Bringing an older studio up to date
Never copy the template over a studio. To add this format, compare the studio's `scripts/` and `src/` with the
template's first, then copy what the studio has not changed: `scripts/` (`retention.py`, `publish.py`, `bgm.py`,
`qa_audit.py`, `mix_audio.py`, `tighten_pauses.py`, `tts.py`, `voice_check.py`, `script_check.py`, `build-video.ts`,
`pipeline.ts`, `storyboard.ts`, `render-headless.ts`) and `src/`
(`headless/overlays.ts`, `headless/client.ts`, `remotion/Overlays.tsx`, `remotion/Final.tsx`). Merge by hand
anything the studio has tuned. Leave `lab/`, `projects/` and `params/` alone.
