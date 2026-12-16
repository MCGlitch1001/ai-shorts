---
name: ai-mc-shorts
description: End-to-end Minecraft explainer video maker for Linux, macOS and Windows. Makes vertical Shorts (1080x1920, 30-70 s, the default) and wide 16:9 long-form videos (1920x1080) from real gameplay with an AI or recorded voiceover. Picks high-retention topics, verifies facts in-game, writes and checks scripts, makes narration with word timings, films scenes in a portable offline/headless Minecraft sandbox, edits the final MP4 with Minecraft-font captions, whip pans and the real HUD, and runs automatic QA checks. Use whenever the user asks for a Minecraft Short, Minecraft video, explainer, "perfect way to", "rarest", "with nothing", trap or escape video, runs /ai-mc-shorts, or asks for Minecraft topic ideas, scripts, shot plans or edits.
---

# Minecraft videos, end to end (`ai-mc-shorts`)

You turn a one-line request into a finished video file. Every scene is real Minecraft: the Scene Engine builds the set,
acts the player and mobs from a plan you write, records it, and exports the cameras. A voice is generated with word
timings, and the editor cuts everything on the words.

Two formats:
- **short** (default, the main focus): 1080x1920 (9:16), for YouTube Shorts / TikTok / Reels. New Shorts follow the
  retention rules below (55-62 s).
- **wide**: 1920x1080 (16:9), 3-15 min, for normal long-form YouTube. Use it only when the user asks for a long,
  wide, horizontal or "normal YouTube" video. Then also read `references/wide.md`.

## Setup, dependencies & basic config

- **Required dependencies:** `Python 3.9+`, `ffmpeg` / `ffprobe`, and `Java 21` (plus `xvfb-run` on headless Linux). Check with `python3 <skill_dir>/mcs.py doctor` — if anything is missing, install it (or run `mcs.py setup`, which provisions Java 21, Python venv, and the offline Minecraft sandbox automatically).
- **Basic config (ask on first setup):**
  1. **Voice / TTS provider:** `edge` (free, default), `elevenlabs` (API key + voice ID), `openai` (API key / compatible URL), `qwen3`, `kokoro` / `piper` (offline), `custom` (API key + base URL + model/voice), or `file` (user's own recording).
  2. **Filming mode:** `--headless` (recommended on Linux/SSH/background) or desktop window (`--no-headless`), and `--no-shaders` if running without a GPU.

## Working folder (`mc-pipeline/`)

Keep all video projects, queues, helper scripts, renders, and scratch work inside a dedicated `mc-pipeline/` folder in the user's main working directory — never clutter the skill folder or the user's repository root with project/scratch files. `mcs.py new <topic-name>` creates `mc-pipeline/<topic-name>/` automatically when run from the working directory (or pass `--dir <path>/mc-pipeline`).

## Retention Shorts (the default for new Shorts)

Read `references/archetypes.md` before writing. In short:

- **Four archetypes:** `exploit_compact`, `update_news`, `two_in_one_hack`, `iterative_discovery`.
- **Six beats, one paragraph each:** hook, proof, reset, progression, payoff, closer. 135-175 words, 55-62 s.
  The linter rejects banned openers, a missing or mistimed mid-video reset and flat walkthroughs.
- **Left-out answer:** before the script, write `left-out.json`: one obvious answer (6 in 10 casual players know it)
  that the video never says, shows or hints at. No "only", "best" or "nothing else": everything said must be true
  (`references/left-out.md`, checked by `engine/tools/leftout.py`).
- **Brand:** a selectable comment catalyst (`edition_reveal`, `deliberate_omission`, `understated_claim`) and an
  optional signature gag (a block palette swap that is never mentioned).
- **Picture:** average shot 1.6-2.2 s (static 3.2 s max), aerial, wide, close and HUD shots alternating, bright
  lighting; numbers and comparisons built in 3D (lines, counters, towers), never flat graphs.
- **Sound and text:** 165 words a minute, tight gaps, a lo-fi bed under the voice.
- **Delivery:** an anti-spoiler publish pack and a measured post-render audit.

`python3 mcs.py new <name> --no-retention` gives the older, faster style (also what wide videos use).

## Outro (every video)

Every video, Short or wide, ends on the same outro while the player keeps hopping here and there and punching the air,
looking up into a camera set a little above head height. The outro is **filmed once** and **said twice**, one version
per platform, and the picture and sound fade to black over the last words:

| Platform | File | The voice says |
|---|---|---|
| YouTube | `short.mp4` | "Like, subscribe, and send this to **\<recipient\>** who also plays Minecraft!" |
| Instagram | `short.ig.mp4` | "Like, follow, and send this to **\<recipient\>** who also plays Minecraft!" |

- **The recipient is yours:** write `outro.json` (`{"adjective": "your noob friend"}`) before the voice step: the phrase
  for the kind of player who should get THIS video, up to three words (your noob friend, a creeper-scared mate, your
  redstone-obsessed buddy, a lag-hating AFK-farm player...). The key stays `adjective`.
  Describe a player. `mcs.py script` fails until it is valid.
- **The words are not in `script.txt`:** don't write an ending of this kind and don't change the lines. `mcs.py voice` makes
  the video's voice and then `outro.yt.wav` / `outro.ig.wav` (same voice, lengths in `outro.json`). The script rules
  (word count, beats) never count the outro.
- **The scene:** `mcs.py template plan outro --write`, sized to the longer of the two lines. You choose the `"set"` /
  `"stage"` so it matches the video's world (the arena, the build, the biome). Keep the `walk`, `jump` and `swing` actions
  and the `outro` camera: `check` fails without them. Keep the set clear between the player and the camera (z 0 to 6).
- **Edit:** one unbroken shot, `outro/outro`, starting 0.4 s after the video's last word (`"outro": true` in its edit
  shot; the storyboard and edit templates do this). `mcs.py edit` renders the video once up to the outro
  (`short.master.mp4`: the outro's picture, no voice, no captions) and then makes each platform's file from it in about
  15 s: its voice at the video's own loudness, its captions (Minecraft font; "like", "subscribe", "follow" red, the
  adjective yellow), and the fade. The fade starts 0.3 s before the last word ends, lasts 0.5 s, and the video ends on black.
- **A channel's handle:** a finish step can add an account handle per platform in the same pass:
  `ending.render_variant(project, edit_cfg, "yt", dst, overlay=(png, x, y))`. The handle fades with the picture. Nothing else is
  filmed or edited twice.

## The loop (follow it exactly)

Run `mcs.py` using its path from this skill's folder (e.g. `python3 <skill_dir>/mcs.py ...`, or `python` on Windows). Reference files (`references/*.md`) live inside `<skill_dir>/references/`.

1. Check the machine: `python3 mcs.py doctor`. If anything is MISSING or not configured yet, run setup **inside this skill**:
   - **Portable Minecraft (headless):** pass `--headless` (recommended on Linux/SSH or background filming; saves `headless: true` to `config.json` so `preview`/`film` run headless automatically).
   - **Voice agent (TTS):** let the user choose (or default to `edge` in autopilot): `edge` (free), `kokoro` (offline neural), `piper` (ultra-light offline), `elevenlabs`, `openai`, `qwen3`, `custom`, or `file`.
   - Run: `python3 mcs.py setup --headless --tts <provider>` (add `--voice <id>`, `--api-key <key>`, `--base-url <url>`, `--no-shaders`, `--whisper` if needed), then `python3 mcs.py doctor` again.
   - Change settings anytime with `python3 mcs.py config --show` / `--headless` / `--no-headless` / `--tts <provider>` / `--voice <id>`.
2. Make the project: `python3 mcs.py new <topic-name>` (add `--format wide` for 16:9). It prints the project folder.
3. Ask what to do: `python3 mcs.py next <project folder>`. It prints the current step (1-9), the one file to read, what
   to write, and the exact commands to run.
4. Do exactly that, then run `next` again. Repeat until it prints `ALL DONE`.

Rules for the loop:
- **Copy commands from `next`; never invent one.** Start every JSON file from a template
  (`python3 mcs.py template plan <scene> --write`, `python3 mcs.py template edit --write`) and change only what the
  step needs. Never invent JSON keys: look them up in `engine/README.md` (plans) or at the top of
  `engine/tools/edit.py` (edits).
- **Read a reference file when `next` points to it**, not all of them up front.
- **When a command fails, read its last lines**: they say what is wrong. Fix that one thing and run the same command
  again. If the same error comes back 3 times, stop and tell the user what you tried.
- **`preview`, `film` and `edit` print two lines:** a progress bar, then the error and warning counts with the latest one. The full output (QA, `smooth:` and audit lines) is in `preview.log`, `film.log` or `edit.log` in the project folder: read it after every run. `--verbose` prints it all instead.
- **QA lines are automatic checks, not crashes.** `QA FAIL` = a visible bug (a mob teleporting or jittering in place,
  something moving impossibly fast, black frames, a frozen or too-fast camera, a long pause, wrong loudness). The run
  keeps going so you can act: fix every FAIL and run the step again; look at the seconds of every WARN yourself.
- Minecraft opens a window and plays by itself while filming. Tell the user not to touch it until it finishes.

## The 9 steps `next` walks you through

| # | Step | You make (in the project folder) | Read | Main command |
|---|---|---|---|---|
| 1 | Topic | `1-topic.md` | `references/topics.md` | `python3 scripts/yt_search.py "<idea>"` |
| 2 | Facts | `2-facts.md` | `references/script.md` Part 1 | in-game tests: `scene.py run <test> --record` |
| 3 | Script | `script.txt` (one sentence per line; retention: 6 paragraphs) | `references/archetypes.md` / `script.md` Parts 2-3 | `python3 mcs.py script` |
| 4 | Voice | `voice.wav`, `words.json`, `lines.json` | `references/tts.md` (only if it fails) | `python3 mcs.py voice` |
| 5 | Shot plan | `storyboard.json` (older style: `5-shots.md`) | `references/archetypes.md`, `shots.md` | `python3 mcs.py storyboard` |
| 6 | Scene plans | `plans/<scene>.json` | `references/plans.md` | `python3 mcs.py check` |
| 7 | Film | `scenes/<scene>/*.mp4` | `references/plans.md` (Recording) | `python3 mcs.py preview`, then `film` |
| 8 | Edit | `edit.json`, the video | `references/edit.md` | `python3 mcs.py edit --check`, then `edit` |
| 9 | Review | `publish_pack.json` with your own pinned comment: one sentence, 6-7 words, that invites a reply (older style: `9-upload.md`) | `references/review.md` | `python3 mcs.py audit`, `publish`, `stop` |

## Autopilot (default) vs. interactive

- **Autopilot:** for a simple request ("make me a Minecraft Short", "make a video about wardens") don't ask a list of
  questions. Run the loop to the end, choosing the topic yourself. Never wait for an API key: the voice falls back to
  the free `edge` voice. Keep the game open between preview and film (the commands from `next` do this).
- **Interactive:** pause only when the user asked to: pick from 5 topic pitches (format in `references/topics.md`),
  approve the script or shot plan, use their own skin (ask for the PNG and slim or wide arms), record their own voice
  (`python3 engine/tools/tts.py speak my_voice.wav --provider file --out voice.wav`), or choose a voice provider
  (`python3 engine/tools/tts.py voices --provider <name>`).

## Ground rules

- **Never start a shader render before reviewing the contact sheets and key frames.** This covers `mcs.py film` and
  `scene.py run --export`, first takes and re-films. First run `preview`, then open (as images) every
  `scenes/<scene>/preview/<camera>_sheet.jpg`. A sheet holds only 8 evenly spaced frames, so also pull and open the key
  frames: the first frame, the last frame and each moment a shot in the edit depends on (hit, spawn, death, explosion,
  item pickup, payoff; times from the logged events):
  `ffmpeg -ss <sec> -i scenes/<scene>/preview/<camera>.mp4 -frames:v 1 -y scenes/<scene>/preview/<camera>_<sec>.jpg`.
  If anything is wrong, fix it, preview again and review again. A command that succeeds is not a review.
- **No made-up facts.** If it isn't verified in `2-facts.md`, it isn't said.
- **Never promise views or money**, and never write titles that promise viewers money.
- **Never copy another creator's video**: not their script, characters, skins, set or title wording. Never clone a
  real creator's voice.
- **Show, don't describe.** If the user is unsure between options, film a 3-second test of each and let them pick.
- **Experimental features** (marked in `engine/README.md`) haven't been filmed in a test. Prefer tested ways; if you
  use one, inspect its frames and tell the user.
- **Nothing hangs.** If a run fails, read the reason printed and the end of `engine/run/scene-engine/game.log`, fix it,
  and report what happened. Close the game when done: `python3 mcs.py stop`.
- **Subagents (optional):** If your agent environment supports subagents or parallel tasks, you may delegate independent heavy steps—such as in-game fact verification, visual inspection of `*_sheet.jpg` / `*_cuts.png`, or final QA review—to a fresh subagent; otherwise run them sequentially.

## The quality bar (each step's reference has the details)

- **Topic:** something players *want* or argue about; the answer can't be guessed from the title.
- **Facts:** every number confirmed in-game or in a named source, with edition and version.
- **Script:** the voice starts on frame 0, the hook is sentence 1, one idea per sentence, no hedging, a twist or
  physical punchline at the end. Pace: ~2.75 words/s (165 a minute) for retention Shorts, ~3.8-4.0 with
  `--no-retention`, ~2.6-3.0 for wide.
- **Shots:** every line shows what its words say, with something built, transformed or happening on camera. Camera
  moves last ~0.45 s or the camera is locked still (no slow drift). Subject ~30-40 % of the frame height in short.
- **Plans:** trigger actions on logged events (`after`), never guessed ticks. Preview first, inspect every
  `*_sheet.jpg`, then film once. Never ignore a `smooth:` FAIL or a `QA FAIL`.
- **Edit:** cut on idea changes (short: every 1.5-2 s; wide: every 2.5-5 s), ~3 whip pans at section changes, `band`
  for HUD shots, Minecraft-font captions in the colour code, -14 LUFS (automatic).
- **Review:** look at the `*_cuts.png` sheet, step through the first second, no QA FAIL left, the review checklist done.

## Command reference

| Task | Command |
|---|---|
| What to do next (always) | `python3 mcs.py next <project>` |
| New project (`--format wide` for 16:9) | `python3 mcs.py new <name> [--format short\|wide] [--archetype <id>] [--catalyst <id>] [--no-retention]` |
| Script brief for the archetype | `python3 mcs.py template script [--write]` |
| Storyboard: make / validate | `python3 mcs.py storyboard [--force]` / `storyboard --check` |
| Publish pack / post-render audit | `python3 mcs.py publish [--force]` / `audit` |
| Dry run of all 4 archetypes (no game) | `python3 mcs.py dryrun [--out <folder>]` |
| Brand settings | `python3 mcs.py config [--archetype <id>] [--catalyst <id>] [--bgm auto\|none\|<file>] [--signature-gag on\|off] [--gag-name <name>]` |
| Starting plan / edit.json | `python3 mcs.py template plan <scene> --write` / `python3 mcs.py template edit --write` |
| Check / set up the machine | `python3 mcs.py doctor` / `python3 mcs.py setup [--headless] [--no-shaders] [--whisper] [--tts <provider>]` |
| View / update skill config | `python3 mcs.py config [--show] [--headless\|--no-headless] [--tts <provider>] [--voice <id>]` |
| Script check / voice / plan check | `python3 mcs.py script` / `voice [--voice ID --speed 1.1 --wpm 165]` / `check` |
| Preview / film / edit / QA | `python3 mcs.py preview` / `film [scene ...]` / `edit [--check]` / `qa` |
| Close the game | `python3 mcs.py stop` |
| Update this skill (only when the user asks; not during a render) | `python3 mcs.py update [--check]` |

The `mcs.py` commands take the project folder as their first argument, or use the current folder when it holds a
`project.json`. Underneath they call the engine tools, which you can also run directly:
`engine/tools/scene.py` (setup, doctor, check, run --preview/--record/--export, stop; `--format`, `--out`,
`--headless`), `engine/tools/tts.py` (speak, voices, setup, test), `engine/tools/edit.py <edit.json> [--check]`,
`engine/tools/qa.py <scene folder | video | edit.json>`, `engine/tools/check_smooth.py <video>`,
`engine/tools/qa_audit.py <video> [--voice voice.wav] [--strict]`,
`scripts/check_script.py <script.txt> [--format wide] [--retention]`, `scripts/yt_search.py "<query>"`.

Voices (`references/tts.md`): `edge` (free, default), `kokoro`, `piper` (offline), `elevenlabs`, `openai` (or any
OpenAI-compatible server), `qwen3` (Qwen3-TTS: Alibaba Cloud key or a local/OpenAI-compatible server), `custom`,
`file` (the user's own recording). Word timings come from the provider or, automatically, from Whisper.

## Tests

`python3 -m unittest discover -s tests` from this skill's folder. The render test needs Pillow and ffmpeg and takes a
few minutes; the rest needs only Python.

## Platform notes

- Linux (desktop or headless/SSH), macOS and Windows 10/11. No Minecraft account or launcher is needed: the first
  film downloads an offline Minecraft sandbox (~1 GB). `--mc-dir <path>` (or `MC_DIR`) lets the editor take the font
  and sounds from an existing Minecraft install.
- Headless Linux: add `--headless` to `preview`/`film` (or set `SCENE_HEADLESS=1`); it uses `xvfb-run` and software
  OpenGL, so exports there skip shaders unless a plan forces them (far too slow without a GPU).
- Shaders (Complementary Reimagined) are on by default for every export; `--preview` and recording never use them.
  Only set `"export": {"shaders": false}` for a deliberately plain vanilla look.

## Fast-path schemas (look up anything else in `engine/README.md`)

- **Scene plan** (`plans/<scene>.json`): `20 ticks = 1 s`; positions `[x, y, z]` relative to the stage origin
  (`y = 0` is the ground). Keys: `name`, `format` (`"short"` or `"wide"`), `length` (ticks), `stage`
  (`{"type": "natural", "seed": "s", "dimension": "overworld|nether|end"}`, omit for superflat), `player`
  (`{"pos", "face", "hand", "offhand", "armor", "hotbar"}`), `mobs` (`[{"id": "c1", "type": "creeper", "at": [0, 0, 4],
  "face": "player", "ai": true}]`), `set` (`floor`, `platform`, `wall`, `box`, `block`, `pedestal`), `models`
  (`assembly`, `hinge`, `bridge`, `puppet`), `actions` (`walk`, `sprint`, `look`, `jump`, `attack`, `use`, `mine`,
  `path`, `sequence`, relative `by`, `"target": "<mob id>"`), `setup`, `watch`, `events`, `props`, `visuals`,
  `cameras` (`frame` + optional `"preset": "hero_hook|two_shot|over_shoulder|orbit_reveal|top_down"`, `move` +
  `"subject"`, `keys`, `pos` + `look`, or `pov`), `export` (`{"width", "height", "fps": 30, "shaders": true,
  "timeOfDay": 1000}`; the size comes from `format` and shaders default on when left out).
- **Retention keys** in `edit.json` (written by the storyboard compiler): `"retention": true`,
  `bgm`, `bgm_lufs`, `beat_sfx`, shot `zoom`, and the overlay kinds `hud_flash`,
  `prohibited_badge`, `cutaway_timelapse`, `day_night_timelapse` in `graphics` (accents only: facts are
  shown with 3D `visuals` in the plans, never as flat graphs).
- **Edit** (`edit.json`): `format`, `voice`, `script`, `words`, `out`, `scenes` (`"scenes"` in a project), `shots`
  (`[{"at": 0 | "phrase[#N]", "src": "scene/camera", "start": 0 | "event[+-sec]" | "column@event", "band", "whip",
  "burst", "speed", "shake", "punch", "split"}]`), `captions` (`{"style": "minecraft", "keywords": {"word": "g"}}`),
  `graphics` (`text`, `death_screen`, `chat`, `iris`, `flash`), `sounds` (`whoosh`, `pop`, `click`, `levelup`, `orb`,
  `hit`, `explode`).
- **Colour code** (captions and graphics): `r` red = danger/bad, `y` yellow = items/numbers, `a` aqua =
  Nether/diamonds/mobs, `g` green = good, `p` purple = enchants/End.
