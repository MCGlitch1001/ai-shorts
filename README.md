# AI Shorts

**Open-source AI agent skills for end-to-end short-form video creation** — works on **Linux, macOS, and Windows** with any AI coding agent (Antigravity, Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Windsurf, etc.).

---

## Quick Install — Copy & Paste a Prompt

### Global Install (Use from anywhere)

```text
Install the skills from https://github.com/MCGlitch1001/ai-shorts.git globally for my device. Ask me which AI agent(s) I use (e.g. Antigravity, Claude Code, Codex/ChatGPT, Gemini CLI, OpenCode, Cursor, Windsurf, or a custom path), install both skills into their global skills/ folder without leaving extra files behind, then check each installed SKILL.md for required dependencies and ask me for basic config.
```
<sub>Installs both skills into your chosen agent(s) so you can trigger them in any workspace, then walks you through voice & environment setup.</sub>

---

### Folder Install (Current project folder only)

**Both (`ai-mc-shorts` + `ai-roblox-shorts`)**
```text
Install both skills from https://github.com/MCGlitch1001/ai-shorts.git into ./skills/ in this folder (clone in a temp dir so there are no git conflicts, and delete the temp clone so only ./skills/ remains). Then check each SKILL.md for required dependencies and ask me for basic config.
```

**Minecraft only (`ai-mc-shorts`)**
```text
Install ai-mc-shorts from https://github.com/MCGlitch1001/ai-shorts.git into ./skills/ai-mc-shorts in this folder (clone in a temp dir so there are no git conflicts, and delete the temp clone so only ./skills/ai-mc-shorts/ remains). Then check its SKILL.md for required dependencies and ask me for basic config.
```

**Roblox only (`ai-roblox-shorts`)**
```text
Install ai-roblox-shorts from https://github.com/MCGlitch1001/ai-shorts.git into ./skills/ai-roblox-shorts in this folder (clone in a temp dir so there are no git conflicts, and delete the temp clone so only ./skills/ai-roblox-shorts/ remains). Then check its SKILL.md for required dependencies and ask me for basic config.
```
<sub>Safe inside existing Git repos — leaves only `./skills/<skill-name>/`, installs dependencies, and keeps all scratch/project work in `mc-pipeline/` or `roblox-pipeline/`.</sub>

---

## What's Included

| Skill | What it builds | Scratch / Studio Folder |
|---|---|---|
| **`ai-mc-shorts`** | Minecraft Shorts (9:16) & wide (16:9) videos with a real offline/headless Minecraft scene engine, captions & QA | `mc-pipeline/` |
| **`ai-roblox-shorts`** | Narrated blocky-3D story shorts rendered in code (Three.js + Remotion) with storyboards, SFX & QA | `roblox-pipeline/` |

### Unified Voice Options (Both Skills)
- **Free:** `edge` (Microsoft Edge neural TTS)
- **Cloud APIs:** `elevenlabs`, `openai`, `qwen3`, or `custom` (any API key + base URL)
- **Offline / Own Voice:** `kokoro`, `piper` (local neural), or `file` (your own `.wav`/`.mp3` recording)

## License

MIT
