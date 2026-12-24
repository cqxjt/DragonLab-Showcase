"""Verify the removable workspace and shell shortcut without touching the live game."""
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import launch

ROOT = Path(__file__).resolve().parents[1]


class EditorLaunch(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_player_surface(self):
        # Build the fixture only from game files. The optional editor is physically absent.
        for source in [*ROOT.glob("*.py"), ROOT / "portrait-pack.json"]:
            shutil.copyfile(source, self.temp / source.name)
        for name in ("index.html", "gallery.js", "motion.js", "characters/gallery/jade-dragon.png"):
            dest = self.temp / "static" / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / "static" / name, dest)
        program = """
import app,sys
from fastapi.testclient import TestClient
assert 'editor' not in sys.modules
with TestClient(app.app,base_url='http://127.0.0.1') as client:
    for path in ('/', '/index.html?editor=true', '/?panel=materials'):
        result = client.get(path)
        assert result.status_code == 200 and '立绘库' in result.text and '/materials/' not in result.text
        assert result.headers['X-Frame-Options']=='DENY'
    for path in ('/api/config', '/gallery.js', '/motion.js', '/characters/gallery/jade-dragon.png'):
        assert client.get(path).status_code == 200, path
    for path in ('/materials/','/materials/index.html','/materials/entry.js','/api/materials/session',
                 '/api/materials/state','/api/materials/image/jade','/editor/catalog.json',
                 '/data/material-candidates/','/data/dragonlab.materials.sqlite3'):
        assert client.get(path).status_code==404, path
"""
        env = {k: v for k, v in os.environ.items() if k.upper() not in (*launch.KEYS, "PYTHONPATH")}
        env["DRAGONLAB_DB"] = str(self.temp / "player.db")
        result = subprocess.run([sys.executable, "-X", "utf8", "-c", program], env=env, cwd=self.temp,
                                capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", "replace"))
        self.assertFalse((self.temp / "player.materials.sqlite3").exists())

    def test_desktop_entry(self):
        entry = runpy.run_path(str(ROOT / "editor" / "desktop.pyw"))
        new_process = Mock()
        new_process.poll.return_value = None
        with patch.object(launch, "running", side_effect=[None, None, True, False, True]), \
                patch.object(launch, "open_browser") as show, \
                patch("subprocess.Popen", return_value=new_process) as start:
            for _ in range(3):
                entry["open_home"]()
            self.assertEqual(start.call_count, 1)
            self.assertIn("--no-browser", start.call_args.args[0])
            self.assertNotIn("--live", start.call_args.args[0])
            self.assertEqual(show.call_count, 3)
            show.assert_called_with("home")
        with patch.object(launch, "running", side_effect=launch.LaunchError("other app")), \
                patch("subprocess.Popen") as start:
            with self.assertRaises(launch.LaunchError):
                entry["open_home"]()
            start.assert_not_called()

    def test_launch_url_does_not_inherit_secrets(self):
        with patch.dict(os.environ, {**{name: "fixture-never-share" for name in launch.KEYS},
                                    "ProgramFiles": str(self.temp), "ProgramFiles(x86)": str(self.temp)}), \
                patch("subprocess.run") as run:
            launch.open_browser("home")
            self.assertEqual(run.call_args.args[0][-1], "http://127.0.0.1:8731/")
            self.assertTrue(set(launch.KEYS).isdisjoint(run.call_args.kwargs["env"]))

    def test_separate_window_keeps_active_lab_visible(self):
        chrome = self.temp / "Google/Chrome/Application/chrome.exe"
        chrome.parent.mkdir(parents=True)
        chrome.touch()
        with patch.dict(os.environ, {**{name: "fixture-never-share" for name in launch.KEYS},
                                    "ProgramFiles": str(self.temp), "ProgramFiles(x86)": str(self.temp)}), \
                patch("subprocess.Popen") as start, patch("subprocess.run") as fallback:
            launch.open_browser("home")
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0],
                             [str(chrome), "--new-window", "http://127.0.0.1:8731/"])
            self.assertTrue(set(launch.KEYS).isdisjoint(start.call_args.kwargs["env"]))
            fallback.assert_not_called()

    def test_home_needs_no_workbench(self):
        entry = runpy.run_path(str(ROOT / "editor" / "desktop.pyw"))
        with patch.object(launch, "running", return_value=False), \
                patch.object(launch, "open_browser") as show, \
                patch("http.client.HTTPConnection", side_effect=AssertionError("No editor dependency")):
            entry["open_home"]()
            show.assert_called_once_with("home")
