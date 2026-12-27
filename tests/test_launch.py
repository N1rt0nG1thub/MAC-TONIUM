"""CLI, local launcher, GUI dispatch and store integration tests."""

from __future__ import annotations

import io
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from mac_tonium.cli import main
from mac_tonium.config import Config, get_paths
from mac_tonium.gamedb import BUILTIN_FIXES, add_game, match_game_fix
from mac_tonium.gui.server import MacToniumAPI
from mac_tonium.hardware import mock_profile
from mac_tonium.launcher import execute_launch, prepare_launch
from mac_tonium.prefixes import create_prefix, get_prefix
from mac_tonium.runtimes import RuntimeComponent
from mac_tonium.scanners import import_discovered_games, scan_folder, scan_heroic_library, scan_steam_library


class LaunchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.paths = get_paths(self.root / "MAC Home")
        env = patch.dict(os.environ, {"MACTONIUM_HOME": str(self.paths.data_dir)})
        env.start()
        self.addCleanup(env.stop)
        for key in list(os.environ):
            if key.startswith("MACTONIUM_") and key != "MACTONIUM_HOME" or key == "STEAM_COMPAT_DATA_PATH":
                del os.environ[key]
        self.exe = self.root / "Игры с пробелами" / "Game.exe"
        self.exe.parent.mkdir()
        self.exe.write_bytes(b"MZ")
        # Use a synthetic host, and only pass test executables to subprocess.
        self.profile = replace(mock_profile("apple-silicon"), is_mock=False)
        self.engines = {
            "wine": RuntimeComponent("wine", "Wine", "wine", installed=True, path=sys.executable),
            "dxmt": RuntimeComponent("dxmt", "DXMT", "backend", installed=True),
        }

    def plan(self, target=None, **kwargs):
        return prepare_launch(str(target or self.exe), profile=self.profile,
                              paths=self.paths, runtimes=self.engines, **kwargs)

    def cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out), patch("mac_tonium.cli.detect_system", return_value=self.profile), \
                patch("mac_tonium.launcher.discover_runtimes", return_value=self.engines):
            code = main(list(argv))
        self.assertEqual(code, 0, out.getvalue())
        return json.loads(out.getvalue())

    def test_flags_after_target_and_argument_boundary(self):
        with patch("mac_tonium.cli.execute_launch") as spawn:
            plan = self.cli("run", str(self.exe), "--prefix", "steam", "-b", "wine", "--preset",
                            "cinema", "--json", "--dry-run", "--", "-dx11", "--prefix", "literal", "--")
            spawn.assert_not_called()
        self.assertEqual(plan["prefix"]["name"], "steam")
        self.assertEqual(plan["backend"], "wine")
        self.assertEqual(plan["env"]["MACTONIUM_PRESET"], "cinema")
        self.assertEqual(plan["command"][2:], ["-dx11", "--prefix", "literal", "--"])
        self.assertFalse(self.paths.data_dir.exists())

    def test_preflight_and_preview_agree_and_are_read_only(self):
        target = str(self.exe)
        check = self.cli("check-game", target, "--prefix", "test", "--json", "--", "-vulkan")
        preview = self.cli("run", "--dry-run", "--json", target, "--prefix", "test", "--", "-vulkan")
        self.assertEqual(check["selected_backend"], preview["backend"])
        self.assertEqual(check["prefix"], preview["prefix"]["path"])
        self.assertEqual(check["launch_args"], preview["game_args"])
        self.assertFalse(self.paths.data_dir.exists())

    def test_unavailable_target_and_wine_do_not_touch_disk(self):
        bad = self.root / "Absent.exe"
        with patch("mac_tonium.launcher.discover_runtimes", return_value={}), \
                patch("mac_tonium.cli.detect_system", return_value=self.profile), \
                patch("mac_tonium.cli.execute_launch") as launch, redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["run", str(bad)]), 1)
        self.assertIn("Wine", out.getvalue())
        self.assertIn("Absent.exe", out.getvalue())
        launch.assert_not_called()
        self.assertFalse(self.paths.data_dir.exists())

    def test_library_prefix_preset_and_config_precedence(self):
        create_prefix("saved", backend="wined3d", paths=self.paths)
        game = add_game("My Library", str(self.exe), prefix="saved", paths=self.paths)
        cfg = Config(default_backend="dxmt")
        self.assertEqual(self.plan(game.id, config=cfg).backend, "wined3d")
        os.environ["MACTONIUM_PREFIX"] = "env"
        os.environ["MACTONIUM_BACKEND"] = "wine"
        self.assertEqual(self.plan(game.id).prefix.name, "env")
        self.assertEqual(self.plan(game.id).backend, "wine")
        manual = self.plan(game.id, prefix_name="manual", backend="dxmt")
        self.assertEqual((manual.prefix.name, manual.backend), ("manual", "dxmt"))

    def test_steam_compatdata_uses_full_path_and_round_trip(self):
        compat = self.root / "external drive" / "Steam" / "compatdata" / "1001"
        os.environ["STEAM_COMPAT_DATA_PATH"] = str(compat)
        plan = self.plan()
        self.assertEqual(Path(plan.env["WINEPREFIX"]), compat / "pfx")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["prefix", "path", "default", "--compat", "--to-unix", r"C:\App.exe"]), 0)
        self.assertEqual(Path(out.getvalue().strip()), compat / "pfx" / "drive_c" / "App.exe")
        self.assertFalse(compat.exists())
        self.assertEqual(self.plan(prefix_name="manual").prefix.name, "manual")

    def test_game_args_and_correct_winetricks_prefix(self):
        game = add_game("CS2", str(self.exe), prefix="library", paths=self.paths)
        plan = self.plan(game.id, extra_args=["-vulkan", "-windowed"])
        self.assertNotIn("-dx11", plan.command)
        self.assertEqual(plan.game_args, ["-novid", "-nojoy", "-vulkan", "-windowed"])
        self.assertEqual(plan.backend, "wine")
        self.assertEqual(shlex.split(plan.winetricks_command)[1:3],
                         [f"WINEPREFIX={plan.prefix.path}", f"WINE={sys.executable}"])
        self.assertEqual(plan.anticheat["status"], "partial")

    def test_installers_and_host_working_directory(self):
        msi = self.exe.with_suffix(".msi")
        msi.touch()
        plan = self.plan(msi)
        self.assertEqual(plan.command[1:3], ["msiexec", "/i"])
        self.assertTrue(plan.command[3].endswith("Game.msi"))
        self.assertEqual(Path(plan.cwd), self.exe.parent)

    def test_new_prefix_bootstraps_once_and_real_child_preserves_arguments(self):
        # A tiny stand-in program exercises Popen's real quoting, cwd, environment
        # and exit code on macOS, Linux and Windows without downloading Wine.
        self.exe.write_text(
            "import json, os, sys\n"
            "from pathlib import Path\n"
            "Path('result.json').write_text(json.dumps([os.getcwd(),os.environ['WINEPREFIX'],sys.argv[1:]]))\n"
            "print('child output')\n"
            "sys.exit(7)\n", encoding="utf-8")
        args = ["path with spaces", "$(literal)", "тест"]
        plan = self.plan(extra_args=args, config=Config(default_win_version="win11"))
        real_run = subprocess.run
        calls = []

        def run_child(argv, **kwargs):
            calls.append(argv)
            if argv[1] == "wineboot":
                Path(kwargs["cwd"], "system.reg").touch()
            elif argv[1] != "regedit":
                return real_run(argv, **kwargs)
            return subprocess.CompletedProcess(argv, 0)

        with patch("mac_tonium.launcher.subprocess.run", side_effect=run_child):
            self.assertEqual(execute_launch(plan), 7)
            self.assertEqual(execute_launch(self.plan(extra_args=args)), 7)
        self.assertEqual([c[1] for c in calls], ["wineboot", "regedit", str(self.exe), str(self.exe)])
        self.assertEqual(json.loads((self.exe.parent / "result.json").read_text()),
                         [str(self.exe.parent), plan.prefix.path, args])
        prefix = get_prefix("default", self.paths)
        self.assertEqual(prefix.win_version, "win11")
        self.assertGreater(prefix.last_used, 0)
        log = Path(plan.log_file).read_text(encoding="utf-8")
        self.assertIn("child output", log)
        self.assertNotIn("$(literal)", log)

    def test_first_boot_failure_stops_execution_and_preserves_retry(self):
        plan = self.plan()
        with patch("mac_tonium.launcher.subprocess.run", side_effect=subprocess.CalledProcessError(5, "regedit")) as spawn:
            with self.assertRaises(subprocess.CalledProcessError):
                execute_launch(plan)
        spawn.assert_called_once()
        self.assertTrue((Path(plan.prefix.path) / ".mac-tonium-import-pending").exists())
        self.assertEqual(get_prefix("default", self.paths).last_used, 0)

    def test_dry_run_and_mock_no_side_effects(self):
        with patch("mac_tonium.launcher.subprocess.run") as run, patch("mac_tonium.launcher.subprocess.Popen") as popen:
            self.assertEqual(execute_launch(self.plan(), dry_run=True), 0)
            with self.assertRaises(ValueError):
                execute_launch(replace(self.plan(), mock=True))
            run.assert_not_called()
            popen.assert_not_called()
        self.assertFalse(self.paths.data_dir.exists())

    def test_gui_executes_only_a_live_plan_once(self):
        api = MacToniumAPI(base_dir=self.paths.data_dir, allow_launch=True)
        with patch("mac_tonium.gui.server.detect_system", return_value=self.profile), \
                patch("mac_tonium.launcher.discover_runtimes", return_value=self.engines), \
                patch("mac_tonium.gui.server.execute_launch") as start:
            code, data = api.handle_post("/api/launch/plan", {"target": str(self.exe), "args": '-mode "a b"'})
            self.assertEqual(code, 200)
            self.assertIsNotNone(data["plan_id"])
            self.assertEqual(data["plan"]["game_args"], ["-mode", "a b"])
            payload = {"plan_id": data["plan_id"], "command": ["ignored"]}
            self.assertEqual(api.handle_post("/api/launch/run", payload)[0], 202)
            self.assertEqual(api.handle_post("/api/launch/run", payload)[0], 409)
            start.assert_called_once()
            self.assertEqual(start.call_args.args[0].command[1:], [str(self.exe), "-mode", "a b"])
            self.assertEqual(start.call_args.kwargs, {"wait": False})

    def test_gui_simulation_never_launches(self):
        api = MacToniumAPI(base_dir=self.paths.data_dir, mock="apple-silicon", allow_launch=True)
        with patch("mac_tonium.launcher.discover_runtimes", return_value=self.engines):
            _, data = api.handle_post("/api/launch/plan", {"target": str(self.exe)})
        self.assertIsNone(data["plan_id"])
        self.assertEqual(api.handle_post("/api/launch/run", {})[0], 403)

    def test_exact_matching_of_all_profiles_and_false_positives(self):
        for fix in BUILTIN_FIXES:
            self.assertEqual(match_game_fix(fix.id).id, fix.id)
            for exe in fix.exe_patterns:
                self.assertEqual(match_game_fix(exe.upper(), title="Rust").id, fix.id)
        for name in ("Steam", "old-witcher3.exe.bak", "Hades II", "Rusty", "Gold", "A", "Game"):
            self.assertIsNone(match_game_fix(name, title=name))

    def test_windows_steam_import_preserves_client_prefix_and_uses_appid(self):
        prefix = create_prefix("steam", paths=self.paths)
        steam = Path(prefix.path) / "drive_c" / "Program Files (x86)" / "Steam"
        apps = steam / "steamapps"
        game = apps / "common" / "Example" / "Example" / "Binaries" / "Win64"
        game.mkdir(parents=True)
        (steam / "steam.exe").touch()
        (game / "Example-Win64-Shipping.EXE").touch()
        (apps / "common" / "Example" / "Launcher.exe").touch()
        (apps / "appmanifest_11.acf").write_text('"appid" "11"\n"name" "Example"\n"installdir" "Example"')
        entries = scan_steam_library(steam_root=steam, paths=self.paths)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].prefix, "steam")
        self.assertTrue(entries[0].exe_path.endswith("Shipping.EXE"))
        imported = import_discovered_games(entries, paths=self.paths)
        self.assertEqual(imported[0].backend, "auto")
        self.assertEqual(import_discovered_games(entries, paths=self.paths), [])
        plan = self.plan(imported[0].id, extra_args=["-windowed"])
        self.assertEqual(plan.command[1:], [str(steam / "steam.exe"), "-applaunch", "11", "-windowed"])
        self.assertEqual(plan.cwd, str(steam))
        self.assertFalse(plan.errors)
        self.assertTrue(self.plan(imported[0].id, prefix_name="wrong").errors)

    def test_heroic_uses_manifest_over_size(self):
        (self.exe.parent / "Bigger.exe").write_bytes(b"MZ" * 100)
        manifest = self.root / "installed.json"
        manifest.write_text(json.dumps({"example": {
            "title": "Example", "install_path": str(self.exe.parent), "executable": self.exe.name,
        }}), encoding="utf-8")
        results = scan_heroic_library(manifest)
        self.assertEqual(results[0].exe_path, str(self.exe))

    def test_folder_skips_tools_and_preserves_anticheat_warning(self):
        base = self.root / "Some unknown title"
        binary = base / "Bin" / "Win64" / "Example-Win64-Shipping.EXE"
        binary.parent.mkdir(parents=True)
        binary.touch()
        for name in ("setup.exe", "unins000.exe", "UnityCrashHandler64.exe", "EasyAntiCheat_EOS.exe"):
            (base / name).touch()
        self.assertEqual(len(scan_folder(base)), 1)
        plan = self.plan(base)
        self.assertEqual(plan.target, str(binary))
        self.assertEqual(plan.anticheat["status"], "blocked")
        self.assertTrue(any("EasyAntiCheat" in note for note in plan.warnings))

    def test_per_game_wine_app_and_missing_override(self):
        app = self.root / "Alternative Wine.app"
        loader = app / "Contents" / "Resources" / "wine" / "bin" / "wine"
        loader.parent.mkdir(parents=True)
        loader.touch(mode=0o755)
        loader.chmod(0o755)
        game = add_game("Multiple runtimes", str(self.exe), paths=self.paths, wine_path=str(app))
        saved = self.plan(game.id)
        self.assertEqual(saved.wine_binary, str(loader))
        self.assertIn(str(app), shlex.split(saved.launcher_command))
        missing = self.plan(game.id, wine_path=str(self.root / "not-installed"))
        self.assertTrue(any("not-installed" in error for error in missing.errors))
        with patch.dict(os.environ, {"MACTONIUM_WINE": sys.executable}):
            self.assertEqual(self.plan(game.id).wine_binary, sys.executable)
            self.assertEqual(self.plan(game.id, wine_path=str(app)).wine_binary, str(loader))

    def test_alternate_gptk_app_supplies_own_loader_and_framework(self):
        wine = self.root / "GPTK.app" / "Contents" / "Resources" / "wine"
        (wine / "bin").mkdir(parents=True)
        loader = wine / "bin" / "wine64"
        loader.touch()
        loader.chmod(0o755)
        external = wine / "lib" / "external"
        (external / "D3DMetal.framework").mkdir(parents=True)
        plan = self.plan(wine_path=str(self.root / "GPTK.app"), extra_args=["-dx12"])
        self.assertEqual(plan.backend, "d3dmetal")
        self.assertEqual(plan.wine_binary, str(loader))
        self.assertTrue(plan.env["DYLD_FALLBACK_LIBRARY_PATH"].startswith(str(external)))

    def test_late_registry_import_failure_retries_import_only(self):
        plan = self.plan()

        def initial(argv, **kwargs):
            if argv[1] == "wineboot":
                Path(kwargs["cwd"], "system.reg").touch()
                return subprocess.CompletedProcess(argv, 0)
            raise subprocess.CalledProcessError(2, "regedit")

        with patch("mac_tonium.launcher.subprocess.run", side_effect=initial), self.assertRaises(subprocess.CalledProcessError):
            execute_launch(plan)
        with patch("mac_tonium.launcher.subprocess.run") as run, patch("mac_tonium.launcher.subprocess.Popen") as child:
            execute_launch(self.plan(), wait=False)
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][1], "regedit")
            child.assert_called_once()
            self.assertTrue(child.call_args.kwargs["start_new_session"])
        self.assertFalse((Path(plan.prefix.path) / ".mac-tonium-import-pending").exists())
