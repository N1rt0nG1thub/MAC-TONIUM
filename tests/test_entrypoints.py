"""Verify generated launchers and their argument boundaries on macOS and Linux."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from mac_tonium.bundler import create_game_app_bundle
from mac_tonium.steam_compat import export_steam_compat_tool


@unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "macOS/Linux Bash launchers")
class Entrypoints(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name) / "With spaces"
        self.bin = self.home / ".local" / "bin"
        self.bin.mkdir(parents=True)
        self.env = {**os.environ, "HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin:/bin"}
        self.cli = self.bin / "mac-tonium"
        self.cli.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n', encoding="utf-8")
        self.cli.chmod(0o755)
        self.wrapper = self.bin / "mac-tonium-run"
        shutil.copy2(Path(__file__).resolve().parents[1] / "scripts" / "mac-tonium-run", self.wrapper)
        self.wrapper.chmod(0o755)

    def invoke(self, *argv):
        return subprocess.check_output(list(argv), env=self.env, cwd=self.home, text=True).splitlines()

    def test_bundle_uses_installed_cli_and_preserves_arguments(self):
        path = self.home / "a'b game.exe"
        args = ["--preset", "literal value", "$(literal)"]
        app = create_game_app_bundle("Test", str(path), self.home / "Test.app", prefix="sample",
                                    backend="dxvk", extra_args=args)
        self.assertEqual(self.invoke(app / "Contents" / "MacOS" / "Test"),
                         ["run", str(path), "--prefix", "sample", "--backend", "dxvk", "--", *args])

    def test_steam_wrapper_and_export(self):
        runner = export_steam_compat_tool(self.home / "Tool") / "proton"
        for executable in (self.wrapper, runner):
            with self.subTest(executable=executable):
                self.assertEqual(self.invoke(executable, "waitforexitandrun", "Game.exe", "-a", "a b"),
                                 ["run", "Game.exe", "--", "-a", "a b"])
                self.assertEqual(self.invoke(executable, "run", "Game.exe", "--prefix"),
                                 ["run", "Game.exe", "--detach", "--", "--prefix"])
                self.assertEqual(self.invoke(executable, "getnativepath", r"C:\Game.exe"),
                                 ["prefix", "path", "default", "--compat", "--to-unix", r"C:\Game.exe"])
