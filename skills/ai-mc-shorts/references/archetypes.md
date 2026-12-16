# Retention Shorts: archetypes, script, storyboard, publish

The default for every new Short (`project.json` has `"retention": true`). Where this file disagrees with `script.md`,
`shots.md`, `edit.md` or `review.md`, this file wins for retention Shorts. Wide videos, older projects and
`new --no-retention` keep the older rules.

## The four archetypes

Set with `python3 mcs.py new <name> --archetype <id>` (or the config default).

| id | The video is | Reset beat (the second surprise) | Progression |
|---|---|---|---|
| `exploit_compact` | one exploit, packed tight | a free upgrade that beats what was just shown | each fix creates the next problem |
| `update_news` | a verified change in a named version | the second change nobody is talking about | what it breaks, what it allows |
| `two_in_one_hack` | one build, two payoffs | job two, which the viewer did not see coming | what stops both jobs working at once |
| `iterative_discovery` | attempt, fail, improve | the discovery that changes the design | versions two, three, four |

One full example per archetype is in `references/examples/`. They show the shape; their Minecraft claims are not
verified, so never reuse one without testing it.

## The script: 6 paragraphs, one per beat

135-175 spoken words, about 55-62 s at 165 words a minute. A blank line separates beats, one sentence per line.
The outro (SKILL.md, Outro) is spoken after the closer; it is not one of the six and adds about 5 s.
`python3 mcs.py template script --write --project <project>` writes the brief for the project's archetype.

| Beat | When | What it does | Longest |
|---|---|---|---|
| hook | 0:00-0:03 | a number or a contrarian claim over the biggest picture. 16 words at most; 8 or fewer lands by 0:03 | 6 s |
| proof | 0:03-0:16 | the mechanic, with numbers or side by side | 17 s |
| reset | 0:16-0:34 | a second surprise. Never give away the whole video before this | 14 s |
| progression | 0:22-0:50 | "yes, but..." loops; no 10 s stretch without a turn | 30 s |
| payoff | 0:50-0:57 | the thing actually happening, not a recap | 9 s |
| closer | 0:57-1:01 | one flat sentence that carries the comment catalyst | 6 s |

The linter runs inside `python3 mcs.py script <project>` (and as `scripts/check_script.py --retention`). It fails on:
word count outside 135-175; a banned opener ("if you want to...", "did you know...", "hey guys", "today we...",
"in this video...", "have you ever..."); a hook over 16 words or with no number and no contrarian word; a missing
reset, or one that starts outside 13-34 s; a beat over its limit; a progression that runs flat for over 10 s; the
signature gag said aloud; a closer that doesn't fit its catalyst.

It fixes only what is mechanical (banned openers, filler words when over length, sentences that name the gag) and
keeps your original in `script.orig.txt`. It never invents a fact or a beat: rewrite what still FAILs.

## Comment catalysts

`--catalyst <id>` on `new`, or `config --catalyst <id>` for the default.

| id | The last line |
|---|---|
| `understated_claim` (default) | a flat understatement of a big result, no exclamation |
| `edition_reveal` | names Java or Bedrock. Verify the edition first |
| `deliberate_omission` | flat and true; the left-out answer does the work |

Whatever the catalyst, every retention Short leaves one obvious answer unsaid: `left-out.md`.

## Signature gag (off by default)

A running visual joke nobody mentions: filler blocks in every scene are swapped for one luxury palette (default:
smooth quartz, quartz bricks, polished blackstone bricks).

```
python3 mcs.py config --signature-gag on [--gag-name "quartz standard"]
```

- **Never say it, caption it or put it in the title.** The linter rejects a script that names it.
- Only the plan's `"set"` blocks are swapped, never `"setup"` commands. A plan whose mechanic depends on stone or
  cobblestone opts out with `"signature_gag": false`.
- Change the swaps with `"retention": {"signature_gag": {"palette": {"stone": "gold_block"}}}` in `config.json`.

## Storyboard

`python3 mcs.py storyboard <project>` (after the voice) writes `storyboard.json` with one entry per shot. Fill in
every `on_screen` with what is built or measured in the world, then `frame_0_hook_shot.description`;
`storyboard <project> --check` validates.
`--force` regenerates and discards your edits.

```json
{"version": 1, "format": "short", "archetype": "exploit_compact",
 "frame_0_hook_shot": {"src": "hook/hook", "kind": "motion", "payoff_by_s": 0.5,
                       "description": "a lava bucket fills the frame as it drops into the furnace"},
 "shots": [{"id": 1, "beat": "hook", "at": 0, "t0": 0.0, "t1": 2.1, "shot_type": "close", "camera": "moving",
            "src": "hook/hook", "start": 0, "lighting": "day", "on_screen": "...", "overlays": []}]}
```

- `frame_0_hook_shot` is required. `kind`: `motion`, `anomaly` or `ui_payoff`; the payoff is visible within 2 s.
- `shot_type`: `aerial`, `wide`, `close`, `hud`. Alternate them; `aerial`, `close` and `hud` must each appear.
- Pacing: average shot 1.6-2.2 s. A static shot runs 3.2 s at most, a moving one 4.0 s. If the real voice stretches a
  shot past that, the editor splits it and punches in on the second half.
- `lighting`: bright by default. The plan template sets `time set 6000` and `weather clear`; Nether and End scenes
  get hidden light blocks (`"lighting": "lit"` forces that underground, `"natural"` turns it off).

### Show it in 3D

Every number, distance, comparison or rule is something standing in the world, not a panel on the screen. Add it to the
beat's plan as `"visuals"` (`engine/README.md`, Visuals); at least 3 plans need one, and `check` fails without them.

| The line says | Build |
|---|---|
| a distance, height or range | `measure` (a line drawn from A to B with "5.8 BLOCKS"), `area`, `ripple_rings` |
| a number that changes | `counter`, `stat`, `timer` |
| how much, how many | `tower` (blocks stacking under a counter), `grid`, `staircase` |
| this against that | `versus`, two `tower`s side by side, `verdict` ticks and crosses |
| steps or days | `path`, towers or labels stacked in the world |

No flat graphs: `graphic_diagram` and the `bars` visual fail the checks.

### Overlays

Screen accents only, 3 at most in a video (`hud_flash` and `prohibited_badge` together).

Add to a shot's `overlays`. All take `dur` (seconds, up to 6), `offset` (seconds after the shot starts) and `color`
(`w y a r g p o`).

| kind | Fields | Use it for |
|---|---|---|
| `hud_flash` | `text` | a number or "UPGRADE" slamming in |
| `prohibited_badge` | `x`, `y`, `radius`, `label` | the wrong way of doing it |
| `cutaway_timelapse` | `src: "scene/camera"`, `start`, `factor` (to 64), `label`, `inset` | the slow part, sped up |
| `day_night_timelapse` | `days` | "three in-game days later" |

## Sound and captions (automatic)

- Voice: 165 words a minute, calm and flat (default edge voice `en-US-ChristopherNeural`). `mcs.py voice` cuts gaps
  inside a sentence to 0.18 s and between sentences to 0.30 s. `--wpm <n>` changes the pace.
- Music: one generated lo-fi loop at -22 LUFS under the voice at -14 LUFS. `config --bgm none`, or `--bgm <file>`
  for your own track (only use music you have the rights to).
- SFX: a vanilla sound on each beat change. `"beat_sfx": false` in `edit.json` turns them off.
- Captions: the same Minecraft captions as every other Short, with the key words coloured (`edit.md`). The compiled
  `edit.json` has an empty `captions.keywords`: fill it before rendering.

## Publish pack

`python3 mcs.py publish <project>` writes `publish_pack.json` and `publish_pack.md`: a lowercase Instagram caption
that teases Act 1 only, 3-5 hashtags, a YouTube title under 55 characters and a pinned comment. It rejects anything
that names something first said after Act 1. The agent writes the pinned comment itself, for this video: one
sentence of 6-7 words that makes a viewer want to reply (e.g. a choice or a rating, never a question about the
reset or the twist). Put it in `youtube.pinned_comment` in `publish_pack.json`, then run `publish` again to
re-check (`--force` regenerates the built-in fallback, so don't use it after writing your own).

## Audit

`python3 mcs.py audit <project>` (also runs after every edit) measures the finished file: 48-65 s long (target
55-62), average shot 2.4 s or less with no 4 s stretch without a cut, about -14 LUFS with no silence over 0.5 s, and
captions inside the safe zone. Open `<out>_safezone.png` and check them by eye. Fix every `AUDIT FAIL`.

## Try it without the game

`python3 mcs.py dryrun [--out <folder>]` builds a storyboard and publish pack from each example script.
