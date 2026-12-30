"""Tests for sounds.sh and the hooks that call it. No sound is played: fake
uname, afplay and powershell.exe go first on PATH.
Run: python3 -m unittest discover -s plugins/fa-general/skills/sounds"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "sounds.sh")
HOOKS = os.path.join(HERE, "..", "..", "hooks", "hooks.json")


@unittest.skipUnless(shutil.which("sh"), "no sh on PATH")
class Sounds(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="fa sounds ")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.log = os.path.join(self.dir, "log").replace(os.sep, "/")
        self.bin = os.path.join(self.dir, "bin")
        self.data = os.path.join(self.dir, "data")
        self.config = os.path.join(self.dir, "config")
        os.mkdir(self.bin)
        os.mkdir(self.config)
        self.fake("uname", 'echo "$FAKE_OS"')
        for name in ("afplay", "powershell.exe"):
            self.fake(name, f'echo "{name} $*" >> "$FAKE_LOG"')

    def fake(self, name, body):
        path = os.path.join(self.bin, name)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"#!/bin/sh\n{body}\n")
        os.chmod(path, 0o755)

    def env(self, system, **extra):
        env = {k: v for k, v in os.environ.items()
               if k not in ("CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SESSION_ID")}
        env.update(FAKE_OS=system, FAKE_LOG=self.log, CLAUDE_PLUGIN_DATA=self.data,
                   CLAUDE_CONFIG_DIR=self.config,
                   PATH=self.bin + os.pathsep + env["PATH"], **extra)
        return env

    def run_sh(self, *args, system="Darwin", **extra):
        return subprocess.run([shutil.which("sh"), SCRIPT, *args], env=self.env(system, **extra),
                              capture_output=True, text=True)

    def played(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            lines = f.read().splitlines()
        os.remove(self.log)
        return lines

    def test_each_system_plays_its_own_two_sounds(self):
        for system, player, done, waiting in (
                ("Darwin", "afplay", "Glass.aiff", "Ping.aiff"),
                ("MINGW64_NT-10.0-26300", "powershell.exe", "chimes.wav", "notify.wav")):
            for what, sound in (("done", done), ("input", waiting)):
                p = self.run_sh("play", what, system=system)
                self.assertEqual(p.returncode, 0, p.stderr)
                lines = self.played()
                self.assertEqual(len(lines), 1, lines)
                self.assertTrue(lines[0].startswith(player), lines)
                self.assertIn(sound, lines[0])

    def test_off_silences_until_on(self):
        self.assertIn("sounds: on", self.run_sh("status").stdout)
        self.assertIn("sounds: off", self.run_sh("off").stdout)
        self.run_sh("play", "done")
        self.assertEqual(self.played(), [])
        self.assertIn("sounds: on", self.run_sh("on").stdout)
        self.run_sh("play", "done")
        self.assertEqual(len(self.played()), 1)

    def test_test_plays_both_even_when_off(self):
        self.run_sh("off")
        p = self.run_sh("test")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(len(self.played()), 2)
        self.assertIn("sounds: off", p.stdout)

    def test_unattended_sessions_are_silent(self):
        self.run_sh("play", "done", CLAUDE_CODE_ENTRYPOINT="sdk-cli")
        self.assertEqual(self.played(), [])
        self.run_sh("play", "done", CLAUDE_CODE_ENTRYPOINT="cli")
        self.assertEqual(len(self.played()), 1)

    def test_other_systems(self):
        p = self.run_sh("play", "done", system="Linux")
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertNotEqual(self.run_sh("test", system="Linux").returncode, 0)

    def test_status_reports_a_sound_hook_in_settings(self):
        self.assertNotIn("NOTE", self.run_sh("status").stdout)
        with open(os.path.join(self.config, "settings.json"), "w", encoding="utf-8") as f:
            f.write('{"hooks": {"Stop": [{"hooks": [{"command": "afplay x.aiff"}]}]}}')
        self.assertIn("NOTE", self.run_sh("status").stdout)

    def hush(self, session):
        p = self.run_sh("hush", CLAUDE_CODE_SESSION_ID=session)
        self.assertEqual((p.returncode, p.stdout, p.stderr), (0, "", ""))
        path = os.path.join(self.data, "hush-" + session)
        self.assertEqual(os.path.getsize(path), 0)
        return path

    def test_hush_silences_one_finished_sound(self):
        path = self.hush("a1-B_2")
        p = self.run_sh("play", "done", CLAUDE_CODE_SESSION_ID="a1-B_2")
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        self.assertEqual(self.played(), [])
        self.assertFalse(os.path.exists(path))
        self.run_sh("play", "done", CLAUDE_CODE_SESSION_ID="a1-B_2")
        self.assertEqual(len(self.played()), 1)

    def test_hush_leaves_other_sessions_and_sounds_alone(self):
        path = self.hush("one")
        self.run_sh("play", "done", CLAUDE_CODE_SESSION_ID="two")
        self.assertEqual(len(self.played()), 1)
        self.run_sh("play", "input", CLAUDE_CODE_SESSION_ID="one")
        self.assertEqual(len(self.played()), 1)
        self.assertTrue(os.path.exists(path))

    def test_play_done_deletes_the_hush_file_when_off(self):
        path = self.hush("one")
        self.run_sh("off")
        self.run_sh("play", "done", CLAUDE_CODE_SESSION_ID="one")
        self.assertEqual(self.played(), [])
        self.assertFalse(os.path.exists(path))

    def test_hush_needs_a_valid_session_id(self):
        os.mkdir(self.data)
        before = sorted(os.walk(self.dir))
        for extra in ({}, {"CLAUDE_CODE_SESSION_ID": ""}, {"CLAUDE_CODE_SESSION_ID": "../x"},
                      {"CLAUDE_CODE_SESSION_ID": "a b"}):
            with self.subTest(extra):
                p = self.run_sh("hush", **extra)
                self.assertEqual((p.returncode, p.stdout), (2, ""))
                self.assertIn("CLAUDE_CODE_SESSION_ID", p.stderr)
                self.assertEqual(sorted(os.walk(self.dir)), before)
                self.run_sh("play", "done", **extra)
                self.assertEqual(len(self.played()), 1)

    def test_bad_usage(self):
        for args in ((), ("play",), ("play", "x"), ("loud",)):
            self.assertEqual(self.run_sh(*args).returncode, 2, args)

    def test_hook_commands_play_their_sound(self):
        with open(HOOKS, encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        root = os.path.dirname(os.path.dirname(HERE))
        for event, sound in (("Stop", "Glass"), ("Notification", "Ping")):
            for hook in (h for g in hooks[event] for h in g["hooks"]):
                self.assertTrue(hook["async"], event)
                cmd = hook["command"].replace("${CLAUDE_PLUGIN_ROOT}", root)
                p = subprocess.run([shutil.which("sh"), "-c", cmd], env=self.env("Darwin"),
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertIn(sound, " ".join(self.played()))


if __name__ == "__main__":
    unittest.main()
