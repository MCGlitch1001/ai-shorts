#!/usr/bin/env python3
"""Cross-platform interactive installer for AI Shorts skills."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SKILLS_SRC = REPO_ROOT / "skills"

AGENTS: list[tuple[str, Path]] = [
    ("Antigravity", Path.home() / ".gemini" / "antigravity" / "skills"),
    ("Codex", Path.home() / ".codex" / "skills"),
    ("Claude Code", Path.home() / ".claude" / "skills"),
    ("Gemini CLI", Path.home() / ".gemini" / "skills"),
    ("OpenCode", Path.home() / ".config" / "opencode" / "skills"),
    ("Cursor", Path.home() / ".cursor" / "skills"),
    ("Windsurf", Path.home() / ".codeium" / "windsurf" / "skills"),
]


def get_available_skills() -> list[Path]:
    """Return all skill directories under ./skills."""
    if not SKILLS_SRC.is_dir():
        return []
    return sorted(
        p for p in SKILLS_SRC.iterdir()
        if p.is_dir() and not p.name.startswith(".")
    )


def resolve_skills_dir(raw_path: str) -> Path:
    """Resolve a user-provided path to the target skills directory.

    If the user pasted a direct path to a `skills` or `.skills` folder,
    use it directly. Otherwise treat it as the parent folder and append
    `.skills` (if it already exists) or `skills`.
    """
    cleaned = raw_path.strip().strip('"').strip("'")
    path = Path(cleaned).expanduser().resolve()
    if path.name.lower() in {"skills", ".skills"}:
        return path
    dot_skills = path / ".skills"
    if dot_skills.is_dir():
        return dot_skills
    return path / "skills"


def install_skills_to(target_skills_dir: Path, skills: list[Path]) -> None:
    """Copy skill folders into target_skills_dir."""
    target_skills_dir.mkdir(parents=True, exist_ok=True)
    for skill in skills:
        dest = target_skills_dir / skill.name
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(skill, dest)
        print(f"  [OK] Installed '{skill.name}' -> {dest}")


def prompt_folder_install(skills: list[Path]) -> None:
    """Interactive flow for Folder Install mode."""
    print("\n--- Folder Install ---")
    print("Paste the project folder path (or direct skills/.skills path).")
    raw = input("Target path [.]: ").strip() or "."
    target_dir = resolve_skills_dir(raw)
    print(f"\nInstalling {len(skills)} skill(s) into: {target_dir}")
    install_skills_to(target_dir, skills)


def prompt_agent_install(skills: list[Path]) -> None:
    """Interactive flow for Agent Install mode with search and multi-select."""
    print("\n--- Agent Install ---")
    print("Select one or more agents (e.g. 1,3 or 'all'), or type '/query' to search.")

    filtered = list(enumerate(AGENTS, start=1))
    while True:
        print()
        for idx, (name, path) in filtered:
            print(f"  [{idx}] {name:<14} ({path})")
        other_idx = len(AGENTS) + 1
        print(f"  [{other_idx}] Other          (paste custom skill folder or parent folder)")
        print("  [a] All listed agents")
        print("  [/text] Search/filter agents (e.g. /claude), or [/] to reset")

        choice = input("\nYour selection: ").strip()
        if not choice:
            continue

        if choice.startswith("/"):
            query = choice[1:].strip().lower()
            if not query:
                filtered = list(enumerate(AGENTS, start=1))
            else:
                filtered = [
                    (i, item)
                    for i, item in enumerate(AGENTS, start=1)
                    if query in item[0].lower()
                ]
                if not filtered:
                    print(f"No agents matched '{query}'. Showing all.")
                    filtered = list(enumerate(AGENTS, start=1))
            continue

        targets: list[tuple[str, Path]] = []
        if choice.lower() == "a" or choice.lower() == "all":
            targets = list(AGENTS)
        else:
            tokens = [t.strip() for t in choice.split(",") if t.strip()]
            invalid = False
            for token in tokens:
                if not token.isdigit():
                    invalid = True
                    break
                num = int(token)
                if 1 <= num <= len(AGENTS):
                    targets.append(AGENTS[num - 1])
                elif num == other_idx:
                    raw = input("Paste custom skill folder (or parent folder): ").strip()
                    if raw:
                        targets.append(("Custom", resolve_skills_dir(raw)))
                else:
                    invalid = True
                    break
            if invalid or not targets:
                print("Invalid selection. Please try again.")
                continue

        for name, target_dir in targets:
            print(f"\nInstalling for {name} -> {target_dir}")
            install_skills_to(target_dir, skills)
        break


def main() -> int:
    parser = argparse.ArgumentParser(description="Install AI Shorts skills.")
    parser.add_argument(
        "--mode",
        choices=["folder", "agent"],
        help="Install mode: 'folder' or 'agent'",
    )
    parser.add_argument(
        "--target",
        help="Target path for folder install (or custom agent path)",
    )
    args = parser.parse_args()

    skills = get_available_skills()
    if not skills:
        print("No skills found in ./skills/. Nothing to install.", file=sys.stderr)
        return 1

    print("========================================")
    print("       AI Shorts Skill Installer        ")
    print("========================================")
    print(f"Found {len(skills)} skill(s): {', '.join(s.name for s in skills)}")

    if args.mode == "folder":
        target = resolve_skills_dir(args.target or ".")
        install_skills_to(target, skills)
        return 0

    if args.mode == "agent" and args.target:
        target = resolve_skills_dir(args.target)
        install_skills_to(target, skills)
        return 0

    print("\nChoose install mode:")
    print("  [1] Folder Install  (install into a project's skills/ or .skills/ folder)")
    print("  [2] Agent Install   (install globally for Antigravity, Codex, Claude Code, etc.)")

    while True:
        mode = input("\nSelect mode [1/2]: ").strip()
        if mode == "1":
            prompt_folder_install(skills)
            break
        if mode == "2":
            prompt_agent_install(skills)
            break
        print("Please enter 1 or 2.")

    print("\nDone! Your AI Shorts skills are ready to use.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
