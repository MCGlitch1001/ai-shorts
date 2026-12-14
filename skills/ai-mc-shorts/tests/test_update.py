"""update.py: a skill updates itself from git without losing anything of yours."""
import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))

import update


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


class UpdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo, self.mine = Path(tmp.name) / "repo", Path(tmp.name) / "installed"
        self.skill = self.repo / "skills" / "demo"
        write(self.skill / "SKILL.md", "---\nname: demo\n---\n")
        write(self.skill / "tools" / "a.py", "one\n")
        write(self.skill / "old.md", "old\n")
        self.git("init", "-q")
        self.commit()
        write(self.mine / "SKILL.md", "---\nname: demo\n---\n")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def run_update(self, **kwargs):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            update.update(self.mine, source=str(self.repo), **kwargs)
        return out.getvalue()

    def backups(self):
        return {p.name: p.read_text() for p in (self.mine / update.BACKUP).rglob("*") if p.is_file()}

    def test_installs_then_follows_the_repository(self):
        write(self.mine / "config.json", "mine\n")
        self.run_update()
        self.assertEqual((self.mine / "tools" / "a.py").read_text(), "one\n")
        write(self.skill / "tools" / "a.py", "two\n")
        (self.skill / "old.md").unlink()
        self.commit()
        self.run_update()
        self.assertEqual((self.mine / "tools" / "a.py").read_text(), "two\n")
        self.assertFalse((self.mine / "old.md").exists())
        self.assertEqual((self.mine / "config.json").read_text(), "mine\n")
        self.assertEqual(self.backups(), {})   # nothing of yours was in the way
        self.assertIn("already up to date", self.run_update())

    def test_your_edits_are_kept_as_a_copy(self):
        self.run_update()
        write(self.mine / "tools" / "a.py", "my change\n")
        write(self.skill / "tools" / "a.py", "two\n")
        self.commit()
        self.run_update()
        self.assertEqual((self.mine / "tools" / "a.py").read_text(), "two\n")
        self.assertEqual(self.backups(), {"a.py": "my change\n"})

    def test_check_changes_nothing(self):
        self.assertIn("new: tools/a.py", self.run_update(check=True))
        self.assertFalse((self.mine / "tools").exists())
        self.assertFalse((self.mine / update.RECORD).exists())

    def test_both_skills_ship_the_same_updater(self):
        other = SKILL.parent / "ai-roblox-shorts" / "update.py"
        if not other.exists():
            self.skipTest("only this skill is installed")
        self.assertEqual(other.read_text(), (SKILL / "update.py").read_text())


if __name__ == "__main__":
    unittest.main()
