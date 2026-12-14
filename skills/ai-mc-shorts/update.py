#!/usr/bin/env python3
"""Update this skill from its git repository. Python 3.9+, standard library and git only.

  python3 update.py                 get the newest version
  python3 update.py --check         only say what would change
  python3 update.py --source URL    update from another copy of the repository (remembered for next time)
  python3 update.py --branch NAME   update from a branch or tag (default: the repository's default branch)
  python3 update.py --dir PATH      update the skill installed at PATH (default: the folder this file is in)
On Windows, type `python` where this says `python3`.

Only files that are in the repository are written. Your settings, projects, downloads and game folders are left alone.
A file you changed yourself is copied to .update-backup/ before the new one replaces it.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SOURCE = "https://github.com/MCGlitch1001/ai-shorts.git"
RECORD = ".skill-version.json"     # what the last update installed: this tells your edits from old versions
BACKUP = ".update-backup"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args):
    try:
        r = subprocess.run(["git", "-c", "core.autocrlf=false", *args], capture_output=True, text=True)
    except FileNotFoundError:
        raise SystemExit("git is not installed: get it from https://git-scm.com, then run this again")
    if r.returncode:
        raise SystemExit(f"git {args[0]} failed: {r.stderr.strip()[-400:]}")
    return r.stdout


def skill_name(folder):
    try:
        m = re.search(r"^name:\s*([\w-]+)\s*$", (folder / "SKILL.md").read_text(encoding="utf-8"), re.M)
    except OSError:
        m = None
    if not m:
        raise SystemExit(f"{folder} is not a skill folder (no SKILL.md with a name)")
    return m[1]


def is_source_checkout(folder, name):
    """True when folder is skills/<name> inside a git clone of the skills themselves: `git pull` is the way there."""
    r = subprocess.run(["git", "-C", str(folder), "remote", "get-url", "origin"], capture_output=True, text=True)
    return bool(re.search(r"[/:]ai-shorts(\.git)?/?$", r.stdout.strip())) and folder.parent.name == "skills" \
        and folder.name == name


def plan(folder, new, files, record):
    """(to add, to replace, to delete, your edited files among the last two)"""
    old = record.get("files", {})
    add, replace, delete, edited = [], [], [], []
    for rel, sha in files.items():
        mine = folder / rel
        if not mine.exists():
            add.append(rel)
            continue
        have = digest(mine)
        if have != sha:
            replace.append(rel)
            if have != old.get(rel):
                edited.append(rel)
    for rel, sha in old.items():     # gone from the repository
        mine = folder / rel
        if rel not in files and mine.is_file():
            delete.append(rel)
            if digest(mine) != sha:
                edited.append(rel)
    return add, replace, delete, edited


def update(folder, source=None, branch=None, check=False):
    folder = Path(folder).resolve()
    name = skill_name(folder)
    try:
        record = json.loads((folder / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        record = {}
    source = source or record.get("source") or SOURCE
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "repo"
        git("clone", "--quiet", "--depth", "1", *(["--branch", branch] if branch else []), "--", source, str(clone))
        commit = git("-C", str(clone), "rev-parse", "HEAD").strip()
        new = clone / "skills" / name
        files = {}
        for rel in git("-C", str(clone), "ls-files", "-z", "--", f"skills/{name}").split("\0"):
            if rel and not (clone / rel).is_symlink():
                files[(clone / rel).relative_to(new).as_posix()] = digest(clone / rel)
        if "SKILL.md" not in files:
            raise SystemExit(f"{source} has no skill called {name}")
        add, replace, delete, edited = plan(folder, new, files, record)
        print(f"{name}: version {commit[:7]} from {source}")
        if not (add or replace or delete):
            print("already up to date")
        for label, rels in (("new", add), ("changed", replace), ("removed", delete)):
            for rel in sorted(rels):
                print(f"  {label}: {rel}" + ("  (you edited it: a copy is kept)" if rel in edited else ""))
        if check:
            return 0
        keep = folder / BACKUP / time.strftime("%Y%m%d-%H%M%S")
        for rel in edited:
            (keep / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(folder / rel, keep / rel)
        for rel in add + replace:
            (folder / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(new / rel, folder / rel)
        for rel in delete:
            (folder / rel).unlink()
        (folder / RECORD).write_text(json.dumps({"source": source, "commit": commit, "files": files}, indent=1) + "\n",
                                     encoding="utf-8")
        if add or replace or delete:
            print(f"updated {len(add) + len(replace) + len(delete)} files")
        if edited:
            print(f"your versions of the {len(edited)} edited files are in {keep}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--source")
    ap.add_argument("--branch")
    ap.add_argument("--dir", default=Path(__file__).resolve().parent)
    a = ap.parse_args(argv)
    folder = Path(a.dir).resolve()
    if is_source_checkout(folder, skill_name(folder)):
        raise SystemExit(f"{folder} is inside a git clone of the skills: update it with `git pull`")
    return update(folder, a.source, a.branch, a.check)


if __name__ == "__main__":
    sys.exit(main())
