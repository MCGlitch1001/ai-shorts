# AI Shorts

An open-source (FOSS) collection of AI agent skills for creating AI-generated short-form videos. Works with any AI coding agent (Antigravity, Claude Code, Codex, Gemini CLI, OpenCode, Cursor, Windsurf, etc.) on **Linux, macOS, and Windows**.

## Included Skills

- **`ai-mc-shorts`** — End-to-end Minecraft Shorts (9:16) & wide (16:9) video maker with a real offline/headless Minecraft scene engine, TTS with word timings, and automated QA. Stores all project & scratch work in `aimc-shorts/`.
- **`ai-roblox-shorts`** — Full production pipeline for narrated, captioned blocky-3D story shorts rendered in code (Three.js + Remotion) with automated QA and self-improving studio lessons. Stores all studio & scratch work in `roblox-shorts/`.

---

## Install (Copy & Paste to Your AI Agent)

No manual setup scripts needed — paste one of the prompts below into your AI agent and it will handle the installation, OS/device detection, and dependency setup automatically.

### 1. Global Install (Use from anywhere)

Paste this prompt into your AI agent to install the skills globally for any agent(s) you use:

```text
Install the skills from https://github.com/MCGlitch1001/ai-shorts.git globally.
First ask me which AI agent(s) I want to install for (suggest popular options like Antigravity ~/.gemini/antigravity/skills, Claude Code ~/.claude/skills, Codex ~/.codex/skills, Gemini CLI ~/.gemini/skills, OpenCode ~/.config/opencode/skills, Cursor ~/.cursor/skills, Windsurf ~/.codeium/windsurf/skills, or a custom path — if I give a parent folder, place them inside its skills/ subfolder).
Clone the repo into a temporary system directory (never inside my current folder), copy both ai-mc-shorts and ai-roblox-shorts into the selected agent skills/ folder(s), detect my OS/device and set up any required dependencies cleanly, then delete the temporary clone so no extra files remain.
```

---

### 2. Folder-Specific Install (Current project folder only)

Open your AI agent **inside the folder where you want the skill(s)** and paste one of the 3 prompts below. It will install cleanly even inside an existing Git repository, leaving **only** `./skills/<skill-name>/` behind:

#### Both (`ai-mc-shorts` + `ai-roblox-shorts`)
```text
Install both ai-mc-shorts and ai-roblox-shorts from https://github.com/MCGlitch1001/ai-shorts.git into this folder.
Clone the repo into a temporary directory outside this workspace (so it does not conflict with any existing .git repo here), copy only skills/ai-mc-shorts and skills/ai-roblox-shorts into ./skills/ (create ./skills/ if needed, never .skills/), and delete the temporary clone so the only new files in this folder are inside ./skills/. Then check my OS/device and help set up their dependencies cleanly.
```

#### Minecraft only (`ai-mc-shorts`)
```text
Install the ai-mc-shorts skill from https://github.com/MCGlitch1001/ai-shorts.git into this folder.
Clone the repo into a temporary directory outside this workspace (so it does not conflict with any existing .git repo here), copy only skills/ai-mc-shorts into ./skills/ai-mc-shorts (create ./skills/ if needed, never .skills/), and delete the temporary clone so the only new files in this folder are inside ./skills/ai-mc-shorts/. Then check my OS/device and run/verify its doctor & setup cleanly (keeping all future video projects/scratch work in ./aimc-shorts/).
```

#### Roblox only (`ai-roblox-shorts`)
```text
Install the ai-roblox-shorts skill from https://github.com/MCGlitch1001/ai-shorts.git into this folder.
Clone the repo into a temporary directory outside this workspace (so it does not conflict with any existing .git repo here), copy only skills/ai-roblox-shorts into ./skills/ai-roblox-shorts (create ./skills/ if needed, never .skills/), and delete the temporary clone so the only new files in this folder are inside ./skills/ai-roblox-shorts/. Then check my OS/device and help set up its studio dependencies cleanly inside ./roblox-shorts/.
```

---

## License

MIT
