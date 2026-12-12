# AI Shorts

An open-source (FOSS) collection of AI agent skills for creating AI-generated short-form videos.

## Included Skills

- **`ai-mc-shorts`** — Minecraft AI shorts *(work in progress)*
- **`ai-roblox-shorts`** — Roblox AI shorts

## Quick Start (Linux / macOS / Windows)

Clone the repository and run the interactive installer:

```bash
git clone https://github.com/MCGlitch1001/ai-shorts.git
cd ai-shorts
python3 install.py
```

> **Windows:** If `python3` is not found, use `python install.py`.

## Install Modes

When you run `install.py`, you can choose between two modes:

1. **Folder Install**
   - Installs the skills into a project folder (`skills/` or `.skills/`) so any AI agent running inside that directory can use them.
   - Automatically detects whether you pasted a direct `skills`/`.skills` path or a parent project folder.

2. **Agent Install**
   - Installs the skills globally for one or more AI agents so you can use them from anywhere.
   - Supports multi-select, search/filter, and custom paths:
     - **Antigravity** (`~/.gemini/antigravity/skills`)
     - **Codex** (`~/.codex/skills`)
     - **Claude Code** (`~/.claude/skills`)
     - **Gemini CLI** (`~/.gemini/skills`)
     - **OpenCode** (`~/.config/opencode/skills`)
     - **Cursor** (`~/.cursor/skills`)
     - **Windsurf** (`~/.codeium/windsurf/skills`)
     - **Other** (paste any custom skill folder or parent folder)

## License

MIT
