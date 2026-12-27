"""Tests for runtime discovery and reversible graphics installation."""

from __future__ import annotations

import io
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mac_tonium import graphics
from mac_tonium.cli import main
from mac_tonium.config import Config, get_paths
from mac_tonium.hardware import mock_profile
from mac_tonium.launcher import prepare_launch, setup_game
from mac_tonium.prefixes import create_prefix, get_prefix
from mac_tonium.runtimes import RuntimeComponent, discover_runtimes, install_runtime_archive


class SetupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.paths = get_paths(self.root / "app")
        self.prefix = create_prefix("play", paths=self.paths)
        self.windows = Path(self.prefix.path) / "drive_c" / "windows"
        self.dll = self.windows / "system32" / "d3d11.dll"
        self.dll.write_bytes(b"wine-original")
        self.archive = self.root / "graphics.zip"
        with zipfile.ZipFile(self.archive, "w") as zf:
            zf.writestr("version/x64/d3d11.dll", b"renderer64")
            zf.writestr("version/x64/d3d10core.dll", b"core")
            zf.writestr("version/x32/d3d11.dll", b"renderer32")
            zf.writestr("version/x32/unrelated.dll", b"unrelated")
        install_runtime_archive("dxvk", str(self.archive), paths=self.paths)
        self.component = discover_runtimes(self.paths)["dxvk"]
        self.exe = self.root / "skyrimse.exe"
        self.exe.write_bytes(b"MZ")
        self.engines = {
            "dxvk": self.component,
            "wine": RuntimeComponent("wine", "Wine", "wine", installed=True, path=sys.executable),
            "winetricks": RuntimeComponent("winetricks", "Winetricks", "tool", installed=True, path="/tools/winetricks"),
        }

    def plan(self, **kwargs):
        return prepare_launch(str(self.exe), prefix_name="play", paths=self.paths,
                              profile=replace(mock_profile("apple-silicon"), is_mock=False),
                              runtimes=self.engines, **kwargs)

    def test_native_setup_and_restore(self):
        self.assertFalse(graphics.native_ready(self.component, self.prefix))
        self.assertEqual(self.plan().backend, "wined3d")
        plan = self.plan(setup_graphics=True)
        self.assertEqual(plan.backend, "dxvk")
        (Path(self.prefix.path) / "system.reg").touch()
        with patch("mac_tonium.launcher.subprocess.run") as run:
            setup_game(plan, graphics=True)
            run.assert_not_called()
        self.assertEqual(self.dll.read_bytes(), b"renderer64")
        self.assertEqual((self.windows / "syswow64" / "d3d11.dll").read_bytes(), b"renderer32")
        self.assertFalse((self.windows / "syswow64" / "unrelated.dll").exists())
        self.assertTrue(graphics.native_ready(self.component, self.prefix))
        self.assertEqual(self.plan().backend, "dxvk")
        graphics.install_graphics(self.component, self.prefix)  # idempotent
        graphics.restore_graphics(self.prefix)
        self.assertEqual(self.dll.read_bytes(), b"wine-original")
        self.assertFalse((self.windows / "system32" / "d3d10core.dll").exists())
        self.assertFalse((self.windows / "syswow64" / "d3d11.dll").exists())

    def test_manual_changes_stay_intact(self):
        graphics.install_graphics(self.component, self.prefix)
        self.dll.write_bytes(b"manual")
        with self.assertRaises(ValueError):
            graphics.restore_graphics(self.prefix)
        self.assertEqual(self.dll.read_bytes(), b"manual")
        self.assertEqual((self.windows / "syswow64" / "d3d11.dll").read_bytes(), b"renderer32")

    def test_copy_error_rolls_back(self):
        original = graphics._replace

        def fail_one(src, dest):
            if dest.name == "d3d11.dll" and dest.parent.name == "syswow64":
                raise OSError("disk full")
            original(src, dest)

        with patch("mac_tonium.graphics._replace", side_effect=fail_one), self.assertRaises(OSError):
            graphics.install_graphics(self.component, self.prefix)
        self.assertEqual(self.dll.read_bytes(), b"wine-original")
        self.assertFalse((self.windows / "system32" / "d3d10core.dll").exists())

    def test_winetricks_is_opt_in_and_scoped_to_wine_and_prefix(self):
        (Path(self.prefix.path) / "system.reg").touch()
        plan = self.plan()
        with patch("mac_tonium.launcher.subprocess.run") as run:
            setup_game(plan)
            run.assert_not_called()
            setup_game(plan, winetricks=True)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0], ["/tools/winetricks", "vcrun2022", "xact"])
            self.assertEqual(run.call_args.kwargs["env"]["WINEPREFIX"], self.prefix.path)
            self.assertEqual(run.call_args.kwargs["env"]["WINE"], sys.executable)
        self.assertEqual(get_prefix("play", self.paths).installed_verbs, ["vcrun2022", "xact"])

    def test_setup_dry_run_is_read_only(self):
        with patch.dict(os.environ, {"MACTONIUM_HOME": str(self.paths.data_dir)}), \
                patch("mac_tonium.launcher.discover_runtimes", return_value=self.engines), \
                patch("mac_tonium.cli.detect_system", return_value=replace(mock_profile("intel-mac"), is_mock=False)), \
                patch("mac_tonium.cli.setup_game") as setup, patch("sys.stdout", new_callable=io.StringIO) as out:
            code = main(["setup", str(self.exe), "--graphics", "-b", "dxvk", "--dry-run", "--winetricks"])
        self.assertEqual(code, 0)
        setup.assert_not_called()
        self.assertIn("syswow64/d3d11.dll", out.getvalue())
        self.assertIn("vcrun2022", out.getvalue())
        self.assertFalse((self.paths.prefixes_dir / "default").exists())

    def test_downloaded_zip_detected_without_extension(self):
        def mock_download(url, dest):
            shutil.copyfile(self.archive, dest)

        with patch("mac_tonium.runtimes.urllib.request.urlretrieve", side_effect=mock_download):
            target = install_runtime_archive("dxvk", "https://example.invalid/asset", paths=self.paths)
        self.assertEqual((target / "version/x64/d3d11.dll").read_bytes(), b"renderer64")

    def test_invalid_update_preserves_working_runtime(self):
        self.archive.write_bytes(b"not a zip")
        with self.assertRaises(ValueError):
            install_runtime_archive("dxvk", str(self.archive), paths=self.paths)
        self.assertEqual((Path(self.component.path) / "x64/d3d11.dll").read_bytes(), b"renderer64")

    def test_empty_directories_are_not_executables_or_graphics(self):
        (self.paths.runtimes_dir / "dxmt").mkdir()
        cfg = Config(custom_runtime_paths={"wine": str(self.root), "winetricks": str(self.root)})
        with patch("mac_tonium.runtimes.WINE_CANDIDATES", ()), patch("shutil.which", return_value=None), \
                patch("mac_tonium.runtimes.DXMT_CANDIDATES", ()):
            results = discover_runtimes(self.paths, cfg)
        self.assertFalse(results["wine"].installed)
        self.assertNotEqual(results["winetricks"].path, str(self.root))
        self.assertFalse(results["dxmt"].installed)
