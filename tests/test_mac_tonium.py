"""Comprehensive stdlib unittest suite for MAC-TONIUM."""

from __future__ import annotations

import io
import json
import plistlib
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path

from mac_tonium.anticheat import check_game_anticheat, scan_game_dir_for_anticheat
from mac_tonium.backends import (
    build_launch_env,
    format_dll_overrides,
    parse_dll_overrides,
    select_backend,
)
from mac_tonium.bundler import create_game_app_bundle, create_launcher_app_bundle
from mac_tonium.cli import main as cli_main
from mac_tonium.config import Config, get_paths, load_config, save_config
from mac_tonium.diagnostics import analyze_log_text, export_diagnostic_report
from mac_tonium.gamedb import add_game, load_library, match_game_fix, remove_game, search_fixes
from mac_tonium.gui.server import MacToniumAPI
from mac_tonium.hardware import (
    detect_bootloader_and_kexts,
    mock_profile,
    parse_system_profiler_gpus,
    pick_primary_gpu,
)
from mac_tonium.launcher import execute_launch, prepare_launch
from mac_tonium.prefixes import (
    build_mac_registry_patch,
    clone_prefix,
    create_prefix,
    delete_prefix,
    list_prefixes,
    unix_to_win_path,
    win_to_unix_path,
)
from mac_tonium.runtimes import RuntimeComponent, install_runtime_archive, sha256_file
from mac_tonium.scanners import import_discovered_games, scan_heroic_library, scan_steam_library
from mac_tonium.shaders import build_shader_cache_env, clear_shader_cache, inspect_shader_caches
from mac_tonium.steam_compat import export_steam_compat_tool
from mac_tonium.tuning import build_controller_env, get_tuning_preset


class HardwareDetectionTests(unittest.TestCase):
    def test_parse_system_profiler_amd_and_intel(self) -> None:
        sample = json.dumps(
            {
                "SPDisplaysDataType": [
                    {
                        "sppci_model": "Intel UHD Graphics 630",
                        "spdisplays_vram_shared": "1536 MB",
                        "spdisplays_metal": "spdisplays_metal2",
                    },
                    {
                        "sppci_model": "AMD Radeon RX 6800 XT",
                        "spdisplays_vram": "16 GB",
                        "spdisplays_metal": "spdisplays_metal3",
                    },
                ]
            }
        )
        gpus = parse_system_profiler_gpus(sample, os_major=14)
        self.assertEqual(len(gpus), 2)
        primary = pick_primary_gpu(gpus)
        assert primary is not None
        self.assertEqual(primary.vendor, "amd")
        self.assertEqual(primary.vram_mb, 16384)
        self.assertEqual(primary.metal_version, "metal3")
        self.assertTrue(primary.is_discrete)

    def test_detect_opencore_and_kexts(self) -> None:
        nvram = "4D1FDA02-38C7-4A6A-9CC6-4BCCA8B30102:opencore-version REL-101-2024-08-05"
        kexts = "as.vit9696.Lilu\nas.vit9696.WhateverGreen\nas.vit9696.VirtualSMC"
        bl, ver, found = detect_bootloader_and_kexts(nvram, kexts)
        self.assertEqual(bl, "OpenCore")
        self.assertEqual(ver, "REL-101-2024-08-05")
        self.assertEqual(found, ["Lilu", "WhateverGreen", "VirtualSMC"])

    def test_mock_profiles(self) -> None:
        m3 = mock_profile("apple-silicon")
        self.assertTrue(m3.is_apple_silicon)
        self.assertFalse(m3.is_hackintosh)

        hack = mock_profile("hackintosh-amd")
        self.assertTrue(hack.is_hackintosh)
        self.assertEqual(hack.bootloader, "OpenCore")
        self.assertEqual(hack.recommended_backend, "dxmt")

        igpu = mock_profile("hackintosh-intel")
        self.assertTrue(igpu.is_hackintosh)
        self.assertEqual(igpu.recommended_backend, "dxvk")


class BackendSelectionTests(unittest.TestCase):
    def test_d3dmetal_rejected_on_hackintosh(self) -> None:
        hack = mock_profile("hackintosh-amd")
        runtimes = {
            "d3dmetal": RuntimeComponent(id="d3dmetal", name="D3DMetal", kind="backend", installed=True),
            "dxmt": RuntimeComponent(id="dxmt", name="DXMT", kind="backend", installed=True),
        }
        selected, _notes, warnings = select_backend("d3dmetal", hack, runtimes)
        self.assertEqual(selected, "dxmt")
        self.assertTrue(any("D3DMetal" in w for w in warnings))

    def test_dx12_prefers_d3dmetal_on_apple_silicon(self) -> None:
        m3 = mock_profile("apple-silicon")
        runtimes = {
            "d3dmetal": RuntimeComponent(id="d3dmetal", name="D3DMetal", kind="backend", installed=True),
            "dxmt": RuntimeComponent(id="dxmt", name="DXMT", kind="backend", installed=True),
        }
        selected, _notes, _warnings = select_backend("auto", m3, runtimes, prefer_dx12=True)
        self.assertEqual(selected, "d3dmetal")

    def test_hackintosh_safe_env_and_dll_overrides(self) -> None:
        hack = mock_profile("hackintosh-amd")
        cfg = Config(metal_hud=True, dll_overrides_global=["xaudio2_7=n,b"])
        runtimes = {
            "dxmt": RuntimeComponent(id="dxmt", name="DXMT", kind="backend", installed=True, path="/opt/dxmt"),
        }
        plan = build_launch_env(
            prefix_path=Path("/tmp/pfx"),
            profile=hack,
            config=cfg,
            runtimes=runtimes,
            requested_backend="dxmt",
            game_overrides={"nvapi64": "d"},
            base_env={},
        )
        self.assertTrue(plan.hackintosh_safe)
        self.assertEqual(plan.env["D3DMETAL_ENABLED"], "0")
        self.assertEqual(plan.env["ROSETTA_ADVERTISE_AVX"], "0")
        self.assertEqual(plan.env["MTL_HUD_ENABLED"], "1")
        self.assertEqual(plan.dll_overrides["d3d11"], "n,b")
        self.assertEqual(plan.dll_overrides["xaudio2_7"], "n,b")
        self.assertEqual(plan.dll_overrides["nvapi64"], "d")
        self.assertIn("d3d11=n,b", format_dll_overrides(parse_dll_overrides(plan.env["WINEDLLOVERRIDES"])))


class PrefixAndGameTests(unittest.TestCase):
    def test_prefix_lifecycle_and_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp)
            info = create_prefix("cyber-bottle", win_version="win11", retina_mode=True, paths=paths)
            self.assertTrue(Path(info.path, "mac-tonium-defaults.reg").exists())
            reg = build_mac_registry_patch("win11", retina_mode=True)
            self.assertIn('"RetinaMode"="Y"', reg)
            self.assertIn('"CurrentBuildNumber"="22631"', reg)

            cloned = clone_prefix("cyber-bottle", "cyber-backup", paths=paths)
            self.assertEqual(cloned.name, "cyber-backup")
            self.assertEqual(len(list_prefixes(paths)), 2)

            unix_p = win_to_unix_path(r"C:\Program Files\Game\game.exe", Path(info.path))
            self.assertTrue(str(unix_p).endswith("game.exe"))
            win_p = unix_to_win_path(str(unix_p), Path(info.path))
            self.assertTrue(win_p.startswith("C:\\Program Files"))

            self.assertTrue(delete_prefix("cyber-backup", paths=paths))
            self.assertFalse(delete_prefix("missing-prefix", paths=paths))

    def test_gamedb_matching_and_library_crud(self) -> None:
        fix = match_game_fix(r"C:\Games\Witcher3\bin\x64\witcher3.exe")
        self.assertIsNotNone(fix)
        assert fix is not None
        self.assertEqual(fix.id, "witcher-3")
        self.assertGreaterEqual(len(search_fixes("skyrim")), 1)
        self.assertEqual(len(search_fixes("")), 73)
        sekiro_fix = match_game_fix(r"C:\Games\Sekiro\sekiro.exe")
        self.assertIsNotNone(sekiro_fix)
        assert sekiro_fix is not None
        self.assertEqual(sekiro_fix.id, "sekiro")
        fortnite_fix = match_game_fix(r"C:\Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe")
        self.assertIsNotNone(fortnite_fix)
        assert fortnite_fix is not None
        self.assertEqual(fortnite_fix.id, "fortnite")
        rust_fix = match_game_fix(r"C:\Games\Rust\RustClient.exe")
        self.assertIsNotNone(rust_fix)
        assert rust_fix is not None
        self.assertEqual(rust_fix.id, "rust")
        cs2_fix = match_game_fix(r"C:\Games\CS2\game\bin\win64\cs2.exe")
        self.assertIsNotNone(cs2_fix)
        assert cs2_fix is not None
        self.assertEqual(cs2_fix.id, "cs2")
        for sample_exe, expected_id in [
            (r"C:\Games\Teardown\teardown.exe", "teardown"),
            (r"C:\Games\GMod\gmod.exe", "garrys-mod"),
            (r"C:\Games\Apex\r5apex.exe", "apex-legends"),
            (r"C:\Games\TF2\tf_win64.exe", "team-fortress-2"),
            (r"C:\Games\POSTAL2\postal2.exe", "postal-2"),
            (r"C:\Games\MadMax\madmax.exe", "mad-max"),
        ]:
            m = match_game_fix(sample_exe)
            self.assertIsNotNone(m)
            assert m is not None
            self.assertEqual(m.id, expected_id)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp)
            entry = add_game("Cyberpunk 2077", r"C:\Games\CP2077\Cyberpunk2077.exe", paths=paths)
            self.assertEqual(entry.rating, "gold")
            self.assertEqual(len(load_library(paths)), 1)
            self.assertTrue(remove_game(entry.id, paths=paths))
            self.assertEqual(len(load_library(paths)), 0)


class LauncherBundlerAndRuntimeTests(unittest.TestCase):
    def test_prepare_and_dry_run_launch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp)
            plan = prepare_launch(
                target=r"C:\Games\SkyrimSE\SkyrimSE.exe",
                profile=mock_profile("hackintosh-amd"),
                runtimes={"dxmt": RuntimeComponent("dxmt", "DXMT", "backend", installed=True)},
                paths=paths,
            )
            self.assertEqual(plan.backend, "dxmt")
            self.assertEqual(plan.matched_fix, "skyrim-se")
            self.assertIn("xaudio2_7=n,b", plan.env["WINEDLLOVERRIDES"])
            self.assertEqual(execute_launch(plan, dry_run=True), 0)

    def test_profile_does_not_force_a_missing_runtime(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = prepare_launch("SkyrimSE.exe", paths=get_paths(tmp), runtimes={},
                                  profile=mock_profile("hackintosh-amd"))
            self.assertEqual(plan.recommended_backend, "dxmt")
            self.assertEqual(plan.backend, "wined3d")
            self.assertTrue(any("DXMT" in w for w in plan.warnings))
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_runtime_zip_install_with_sha256(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "dxmt-test.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("dxmt/d3d11.dll", b"fake-dll-bytes")
            digest = sha256_file(archive)

            paths = get_paths(root / "data")
            installed = install_runtime_archive("dxmt", str(archive), expected_sha256=digest, paths=paths)
            self.assertTrue((installed / "dxmt" / "d3d11.dll").exists())

            with self.assertRaises(ValueError):
                install_runtime_archive("dxmt", str(archive), expected_sha256="deadbeef", paths=paths)

    def test_bundle_creation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game_app = create_game_app_bundle(
                app_name="Hollow Knight",
                exe_path="/Games/HollowKnight/hollow knight.exe",
                output_path=root / "Hollow Knight.app",
                backend="dxmt",
            )
            plist = plistlib.loads((game_app / "Contents" / "Info.plist").read_bytes())
            self.assertEqual(plist["CFBundleDisplayName"], "Hollow Knight")
            self.assertTrue(plist["NSHighResolutionCapable"])

            launcher_app = create_launcher_app_bundle(root / "MAC-TONIUM.app")
            launcher_plist = plistlib.loads((launcher_app / "Contents" / "Info.plist").read_bytes())
            self.assertEqual(launcher_plist["CFBundleIdentifier"], "io.mactonium.launcher")

    def test_config_roundtrip_and_cli_doctor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp)
            save_config(Config(metal_hud=True, language="en"), paths)
            loaded = load_config(paths)
            self.assertTrue(loaded.metal_hud)
            self.assertEqual(loaded.language, "en")

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["doctor", "--mock", "hackintosh-amd", "--json"])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["profile"]["is_hackintosh"])

    def test_gui_api_endpoints(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            api = MacToniumAPI(mock="apple-silicon", base_dir=Path(tmp))
            code, status = api.handle_get("/api/status", {})
            self.assertEqual(code, 200)
            self.assertTrue(status["profile"]["is_apple_silicon"])

            code, created = api.handle_post("/api/prefixes", {"name": "games-1", "win_version": "win10"})
            self.assertEqual(code, 201)
            self.assertEqual(created["prefix"]["name"], "games-1")

            code, gcreated = api.handle_post(
                "/api/games",
                {"title": "Hades", "exe_path": r"C:\Games\Hades\Hades.exe", "prefix": "games-1"},
            )
            self.assertEqual(code, 201)
            game_id = gcreated["game"]["id"]

            code, plan_res = api.handle_post("/api/launch/plan", {"target": game_id})
            self.assertEqual(code, 200)
            self.assertEqual(plan_res["plan"]["matched_fix"], "hades")

            code, _ = api.handle_delete(f"/api/games/{game_id}")
            self.assertEqual(code, 200)

            code, presets = api.handle_get("/api/presets", {})
            self.assertEqual(code, 200)
            self.assertGreaterEqual(len(presets["presets"]), 5)

            code, diag = api.handle_post("/api/analyze", {"log_text": "vcruntime140.dll not found"})
            self.assertEqual(code, 200)
            self.assertEqual(diag["issues"][0]["code"], "MISSING_VCRUN")

            code, rep = api.handle_post("/api/report", {})
            self.assertEqual(code, 200)
            self.assertIn("Diagnostic Report", rep["markdown"])


class V2TechnologyTests(unittest.TestCase):
    def test_shader_cache_env_and_cleanup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp)
            env = build_shader_cache_env("witcher-3", "dxmt", paths=paths, enabled=True)
            self.assertEqual(env["DXMT_SHADER_CACHE"], "1")
            cache_dir = Path(env["DXMT_SHADER_CACHE_PATH"])
            (cache_dir / "pipeline.cache").write_bytes(b"123456")
            stats = inspect_shader_caches(paths)
            self.assertEqual(stats[0].file_count, 1)
            self.assertEqual(clear_shader_cache("witcher-3", paths=paths), 1)

    def test_tuning_presets_and_controllers(self) -> None:
        perf = get_tuning_preset("performance")
        self.assertTrue(perf.fsr_enabled)
        bat = get_tuning_preset("battery")
        self.assertEqual(bat.fps_limit, 60)
        cinema = get_tuning_preset("cinema")
        self.assertEqual(cinema.fps_limit, 60)
        self.assertFalse(cinema.fsr_enabled)
        self.assertEqual(cinema.env["MVK_CONFIG_FAST_MATH_ENABLED"], "0")
        hack = get_tuning_preset("hackintosh-stable")
        self.assertTrue(hack.hackintosh_safe_override)
        ctrl = build_controller_env("dualsense")
        self.assertEqual(ctrl["SDL_JOYSTICK_HIDAPI_PS5"], "1")

    def test_steam_and_heroic_scanners(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            steamapps = root / "steamapps"
            game_dir = steamapps / "common" / "Witcher3"
            game_dir.mkdir(parents=True)
            (game_dir / "witcher3.exe").write_bytes(b"MZ")
            (steamapps / "appmanifest_292030.acf").write_text(
                '"AppState"\n{\n  "appid" "292030"\n  "name" "The Witcher 3"\n  "installdir" "Witcher3"\n}\n',
                encoding="utf-8",
            )
            found = scan_steam_library(root)
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0].matched_fix_id, "witcher-3")

            heroic_dir = root / "Hades"
            heroic_dir.mkdir()
            (heroic_dir / "Hades.exe").write_bytes(b"MZ")
            heroic_json = root / "installed.json"
            heroic_json.write_text(
                json.dumps({"installed": [{"title": "Hades", "app_name": "hades", "install_path": str(heroic_dir)}]}),
                encoding="utf-8",
            )
            h_found = scan_heroic_library(heroic_json)
            self.assertEqual(len(h_found), 1)
            self.assertEqual(h_found[0].rating, "platinum")

            imported = import_discovered_games(found + h_found, paths=get_paths(root / "data"))
            self.assertEqual(len(imported), 2)

    def test_log_analyzer_and_report_export(self) -> None:
        log = (
            "0024:err:module:import_dll Library vcruntime140.dll not found\n"
            "0024:err:vulkan:mvk-error VK_ERROR_DEVICE_LOST\n"
            "0024:warn:d3d12 not supported on current backend\n"
        )
        issues = analyze_log_text(log)
        codes = {i.code for i in issues}
        self.assertIn("MISSING_VCRUN", codes)
        self.assertIn("MOLTENVK_ERROR", codes)
        self.assertIn("DX12_UNSUPPORTED", codes)

        with tempfile.TemporaryDirectory() as tmp:
            out_md = Path(tmp) / "report.md"
            export_diagnostic_report(out_md, mock_profile("hackintosh-amd"), {}, Config(), log_issues=issues)
            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("Diagnostic Report v2.2.0", md_text)
            self.assertIn("MISSING_VCRUN", md_text)

    def test_steam_compat_exporter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = export_steam_compat_tool(Path(tmp) / "MAC-TONIUM")
            self.assertTrue((out / "compatibilitytool.vdf").exists())
            self.assertTrue((out / "toolmanifest.vdf").exists())
            self.assertTrue((out / "proton").exists())

    def test_anticheat_detection_and_check_game_cli(self) -> None:
        fn = check_game_anticheat(r"C:\Games\Fortnite\FortniteClient-Win64-Shipping.exe", fix_id="fortnite")
        self.assertEqual(fn.status, "blocked")
        self.assertFalse(fn.offline_supported)

        rust = check_game_anticheat(r"C:\Games\Rust\RustClient.exe", fix_id="rust")
        self.assertEqual(rust.status, "partial")
        self.assertTrue(rust.offline_supported)

        with tempfile.TemporaryDirectory() as tmp:
            game_dir = Path(tmp) / "SomeGame"
            eac_dir = game_dir / "EasyAntiCheat"
            eac_dir.mkdir(parents=True)
            (eac_dir / "EasyAntiCheat_EOS.exe").write_bytes(b"MZ")
            hits = scan_game_dir_for_anticheat(game_dir)
            self.assertTrue(any(h[1].startswith("EasyAntiCheat") for h in hits))
            rep = check_game_anticheat(str(game_dir))
            self.assertEqual(rep.status, "blocked")

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["check-game", "cs2", "--mock", "apple-silicon", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["matched_fix"], "cs2")
        self.assertEqual(data["recommended_backend"], "dxmt")
        self.assertEqual(data["anticheat"]["status"], "partial")


if __name__ == "__main__":
    unittest.main()
