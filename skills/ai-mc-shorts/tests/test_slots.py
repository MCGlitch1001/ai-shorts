"""Renders side by side: any number of game slots, and one game closed at a time when memory runs out."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

TOOLS = Path(__file__).resolve().parent.parent / "engine" / "tools"
sys.path.insert(0, str(TOOLS))

import machine
import scene

PLENTY, SHORT = (8.0, 16.0), (0.5, 16.0)
HOLD = """import sys, time, pathlib
sys.path.insert(0, sys.argv[1])
import scene
scene.ROOT = pathlib.Path(sys.argv[2])
scene.claim_slot()
print("claimed", scene.slot_number(scene.GAME_DIR), flush=True)
sys.stdin.read()
"""


class SlotsCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "engine"
        self.root.mkdir()
        (self.root / "build.gradle").write_text("")
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for key in ("GAME_LOCK", "SCENE_MAX_RENDERS", "SCENE_LOW_MEMORY_GB", "SCENE_GAME_GB"):
            os.environ.pop(key, None)
        self.addCleanup(scene.use_slot, scene.ROOT)
        root = mock.patch.object(scene, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        scene.use_slot(self.root)


class ClaimTest(SlotsCase):
    def test_every_command_gets_its_own_slot(self):
        held = []
        try:
            for _ in range(5):
                p = subprocess.Popen([sys.executable, "-c", HOLD, str(TOOLS), str(self.root)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
                held.append(p)
                line = p.stdout.readline()
                while line and not line.startswith("claimed"):
                    line = p.stdout.readline()
                self.assertEqual(line, f"claimed {len(held)}\n")
            self.assertEqual([scene.slot_number(f) for f in scene.existing_slots()], [1, 2, 3, 4, 5])
            self.assertTrue((self.root.parent / "slot5" / "engine" / "build.gradle").exists())
        finally:
            for p in held:
                p.communicate("")
        self.assertFalse(scene.claimed(self.root))   # the slot is free again once its command ends


class MemoryTest(SlotsCase):
    def setUp(self):
        super().setUp()
        scene._low_readings = 0
        self.memory = SHORT
        self.games = []
        for target, name, fake in ((machine, "memory", lambda: self.memory),
                                   (scene, "running_games", lambda: list(self.games))):
            patch = mock.patch.object(target, name, fake)
            patch.start()
            self.addCleanup(patch.stop)

    def game(self, number, since, in_use=True):
        return (scene.slot_dir(number), in_use, since)

    def asks(self, number, times=scene.SHED_AFTER):
        scene.use_slot(scene.slot_dir(number))
        scene._low_readings = 0
        return [scene.must_shed() for _ in range(times)][-1]

    def test_only_the_newest_render_gives_way(self):
        self.games = [self.game(1, 10), self.game(2, 30), self.game(3, 20)]
        self.assertFalse(self.asks(1))
        self.assertFalse(self.asks(3))
        self.assertTrue(self.asks(2))

    def test_a_short_spike_closes_nothing(self):
        self.games = [self.game(1, 10), self.game(2, 20)]
        self.assertFalse(self.asks(2, times=scene.SHED_AFTER - 1))

    def test_one_at_a_time(self):
        self.games = [self.game(1, 10), self.game(2, 20), self.game(3, 30)]
        self.assertTrue(self.asks(3))
        self.games.pop()
        self.assertFalse(self.asks(2))   # too soon after the last one
        stamp = self.root / "run" / ".last-shed"
        old = time.time() - scene.SHED_PAUSE_S - 1
        os.utime(stamp, (old, old))
        self.assertTrue(self.asks(2))

    def test_the_last_render_is_never_closed(self):
        self.games = [self.game(1, 10)]
        self.assertFalse(self.asks(1))

    def test_idle_games_are_closed_before_any_render(self):
        self.games = [self.game(1, 10), self.game(2, 20), self.game(3, 30, in_use=False)]
        with mock.patch.object(scene, "stop") as stop:
            self.assertFalse(self.asks(2))
        stop.assert_called_once()

    def test_a_new_game_waits_for_memory_unless_it_is_the_only_one(self):
        scene.use_slot(scene.slot_dir(2))
        self.memory = (2.0, 16.0)
        self.assertTrue(scene.room_for_game())
        self.games = [self.game(1, 10)]
        self.assertFalse(scene.room_for_game())
        self.memory = PLENTY
        self.assertTrue(scene.room_for_game())


class ReadingTest(unittest.TestCase):
    def test_this_computer_reports_its_memory(self):
        available, total = machine.memory()
        self.assertTrue(0 < available <= total)


class SceneNameTest(SlotsCase):
    def test_same_scene_in_two_projects_gets_two_game_names(self):
        import json
        paths = []
        for proj in ("62-wither", "64-creeper"):
            f = self.root.parent / "videos" / proj / "plans" / "payoff.json"
            f.parent.mkdir(parents=True)
            f.write_text(json.dumps({"length": 40, "cameras": [{"name": "wide", "pos": [0, 2, 5]}]}))
            paths.append(str(f))
        plans = scene.load_plans(paths, write_expanded=True)
        self.assertEqual([name for _, name, _ in plans], ["payoff", "payoff"])   # out/<name>/ stays the scene's
        self.assertEqual([d["name"] for _, _, d in plans], ["62-wither__payoff", "64-creeper__payoff"])
        self.assertEqual([p.name for p, _, _ in plans], ["62-wither__payoff.json", "64-creeper__payoff.json"])
        self.assertEqual(json.loads(plans[0][0].read_text())["name"], "62-wither__payoff")   # what the game reads


if __name__ == "__main__":
    unittest.main()
