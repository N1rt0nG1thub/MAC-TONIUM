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
        self.assertGreaterEqual(len(search_fixes("")), 150)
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
                paths=paths,
            )
            self.assertEqual(plan.backend, "dxmt")
            self.assertEqual(plan.matched_fix, "skyrim-se")
            self.assertIn("xaudio2_7=n,b", plan.env["WINEDLLOVERRIDES"])
            self.assertEqual(execute_launch(plan, dry_run=True), 0)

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
        self.assertEqual(bat.fps_limit, 40)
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
            self.assertIn("Diagnostic Report v", md_text)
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


class V24NewFeaturesTests(unittest.TestCase):
    @staticmethod
    def _build_minimal_pe(is_64bit: bool, dll_names: list[str]) -> bytes:
        import struct

        e_lfanew = 0x80
        opt_size = 0xF0 if is_64bit else 0xE0
        sec_offset = e_lfanew + 4 + 20 + opt_size
        raw_ptr = 0x200
        virt_addr = 0x1000

        # Build .idata payload: N+1 IMAGE_IMPORT_DESCRIPTORs (20 bytes each), followed by DLL strings
        desc_size = (len(dll_names) + 1) * 20
        str_cursor = virt_addr + desc_size
        descriptors = bytearray()
        strings = bytearray()
        for dll in dll_names:
            raw_name = dll.encode("ascii") + b"\x00"
            descriptors.extend(struct.pack("<IIIII", 0, 0, 0, str_cursor, 0))
            strings.extend(raw_name)
            str_cursor += len(raw_name)
        descriptors.extend(b"\x00" * 20)
        idata = bytes(descriptors + strings)

        buf = bytearray(raw_ptr + len(idata))
        struct.pack_into("<H", buf, 0, 0x5A4D)  # MZ
        struct.pack_into("<I", buf, 0x3C, e_lfanew)
        struct.pack_into("<I", buf, e_lfanew, 0x00004550)  # PE\0\0

        machine = 0x8664 if is_64bit else 0x014C
        struct.pack_into("<HHIIIHH", buf, e_lfanew + 4, machine, 1, 0, 0, 0, opt_size, 0x0102)

        opt_off = e_lfanew + 24
        struct.pack_into("<H", buf, opt_off, 0x20B if is_64bit else 0x10B)
        num_rva_off = opt_off + (108 if is_64bit else 92)
        data_dir_off = opt_off + (112 if is_64bit else 96)
        struct.pack_into("<I", buf, num_rva_off, 16)
        # Import Directory = index 1
        struct.pack_into("<II", buf, data_dir_off + 8, virt_addr, desc_size)

        # Single section header (.idata)
        buf[sec_offset : sec_offset + 6] = b".idata"
        struct.pack_into("<IIII", buf, sec_offset + 8, len(idata), virt_addr, len(idata), raw_ptr)
        buf[raw_ptr : raw_ptr + len(idata)] = idata
        return bytes(buf)

    def test_pe_analyzer_32_64_bit_and_imports(self) -> None:
        from mac_tonium.engine_detect import detect_game_engine
        from mac_tonium.pe_analyzer import analyze_pe

        with tempfile.TemporaryDirectory() as tmp:
            exe_dx12 = Path(tmp) / "UnknownDX12.exe"
            exe_dx12.write_bytes(
                self._build_minimal_pe(True, ["KERNEL32.dll", "d3d12.dll", "vcruntime140.dll", "d3dcompiler_47.dll"])
            )
            res12 = analyze_pe(exe_dx12)
            self.assertTrue(res12.is_valid_pe)
            self.assertEqual(res12.arch, "64-bit")
            self.assertEqual(res12.dx_version, "dx12")
            self.assertEqual(res12.recommended_backend, "d3dmetal")
            self.assertIn("vcrun2019", res12.required_winetricks)
            self.assertIn("d3dcompiler_47", res12.required_winetricks)
            self.assertEqual(res12.auto_dll_overrides.get("d3dcompiler_47"), "n,b")

            exe_dx9 = Path(tmp) / "OldGame32.exe"
            exe_dx9.write_bytes(self._build_minimal_pe(False, ["USER32.dll", "d3d9.dll"]))
            res9 = analyze_pe(exe_dx9)
            self.assertEqual(res9.arch, "32-bit")
            self.assertEqual(res9.dx_version, "dx9")
            self.assertEqual(res9.recommended_backend, "dxvk")

            exe_unity = Path(tmp) / "IndieUnity.exe"
            exe_unity.write_bytes(self._build_minimal_pe(True, ["UnityPlayer.dll", "d3d11.dll"]))
            eng = detect_game_engine(exe_unity)
            self.assertEqual(eng.engine, "Unity")
            self.assertEqual(eng.dx_version, "dx11")
            self.assertEqual(eng.recommended_backend, "dxmt")

    def test_runtime_update_github_release_with_sha256(self) -> None:
        from mac_tonium.runtimes import sha256_file, update_runtime

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            archive = Path(tmp) / "dxmt-v0.30-builtin.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("dxmt/d3d11.dll", b"dxmt-dll")
            digest = sha256_file(archive)

            rel_payload = {
                "tag_name": "v0.30",
                "assets": [
                    {
                        "name": "dxmt-v0.30-builtin.tar.gz",
                        "browser_download_url": "https://example.invalid/dxmt-v0.30-builtin.tar.gz",
                        "digest": f"sha256:{digest}",
                    }
                ],
            }
            plan = update_runtime("dxmt", paths=paths, dry_run=True, release_data=rel_payload)
            self.assertTrue(plan["dry_run"])
            self.assertEqual(plan["version"], "v0.30")
            self.assertEqual(plan["expected_sha256"], digest)

    def test_steam_inject_native_macos(self) -> None:
        from mac_tonium.steam_compat import inject_native_steam

        with tempfile.TemporaryDirectory() as tmp:
            steam_root = Path(tmp) / "Steam"
            (steam_root / "config").mkdir(parents=True)
            (steam_root / "steamapps").mkdir(parents=True)
            (steam_root / "steamapps" / "appmanifest_1091500.acf").write_text(
                '"AppState"\n{\n\t"appid"\t\t"1091500"\n\t"name"\t\t"Cyberpunk 2077"\n}\n',
                encoding="utf-8",
            )
            cfg = steam_root / "config" / "config.vdf"
            cfg.write_text('"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t}\n\t\t}\n\t}\n}\n', encoding="utf-8")

            res = inject_native_steam(steam_root=steam_root)
            self.assertEqual(res["status"], "injected")
            self.assertIn("0", res["injected_app_ids"])
            self.assertIn("1091500", res["injected_app_ids"])
            self.assertTrue((steam_root / "compatibilitytools.d" / "MAC-TONIUM" / "proton").exists())
            self.assertTrue((steam_root / "config" / "config.vdf.mactonium.bak").exists())
            updated_vdf = cfg.read_text(encoding="utf-8")
            self.assertIn('"CompatToolMapping"', updated_vdf)
            self.assertIn('"MAC-TONIUM"', updated_vdf)

    def test_recipes_json_loading_and_db_sync(self) -> None:
        from mac_tonium.gamedb import get_all_fixes, sync_recipes_from_github

        fixes = get_all_fixes()
        self.assertGreaterEqual(len(fixes), 150)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            (paths.recipes_dir / "custom.json").write_text(
                json.dumps(
                    {
                        "id": "custom-indie-test",
                        "title": "Custom Indie Test",
                        "exe_patterns": ["customindie.exe"],
                        "rating": "platinum",
                        "recommended_backend": "dxmt",
                    }
                ),
                encoding="utf-8",
            )
            loaded = get_all_fixes(paths)
            self.assertTrue(any(f.id == "custom-indie-test" for f in loaded))

            dry = sync_recipes_from_github(
                paths=paths,
                dry_run=True,
                contents_payload=[
                    {"name": "expanded_hits.json", "download_url": "https://example.invalid/expanded_hits.json"}
                ],
            )
            self.assertEqual(dry["files_found"], ["expanded_hits.json"])

    def test_common_autofixes_wasd_fullscreen_video_upscaling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            plan = build_launch_env(
                prefix_path=Path(tmp) / "pfx",
                profile=mock_profile("apple-silicon"),
                config=Config(),
                runtimes={"dxmt": RuntimeComponent(id="dxmt", name="DXMT", kind="backend", installed=True, path="/opt/dxmt")},
                requested_backend="dxmt",
                paths=paths,
            )
            self.assertEqual(plan.env.get("WINE_KEYBOARD_LAYOUT"), "00000409")
            self.assertIn("DisableFullscreenOptimizations", plan.env.get("__COMPAT_LAYER", ""))
            self.assertEqual(plan.dll_overrides.get("mfplat"), "n,b")
            self.assertEqual(plan.dll_overrides.get("quartz"), "n,b")
            self.assertEqual(plan.env.get("DXMT_METALFX_SPATIAL_SWAPCHAIN"), "1")


class V25ReleasePlanTests(unittest.TestCase):
    def test_wine_manager_builds_bindings_tools_and_deps(self) -> None:
        from mac_tonium.wine_manager import (
            discover_wine_builds,
            ensure_open_files_limit,
            install_dependencies,
            install_wine_build,
            resolve_wine_binary,
            run_wine_tool,
            use_wine_build,
        )

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            archive = Path(tmp) / "wine-cx.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("bin/wine64", b"#!/bin/sh\n")
            install_wine_build("wine-cx", str(archive), paths=paths)
            builds = discover_wine_builds(paths)
            self.assertTrue(any(b.id == "wine-cx" for b in builds))

            use_wine_build("wine-cx", target_game_or_prefix="cyberpunk-2077", paths=paths)
            resolved = resolve_wine_binary("cyberpunk-2077", paths=paths)
            self.assertIsNotNone(resolved)
            self.assertIn("wine-cx", str(resolved))

            tool_res = run_wine_tool("cfg", prefix_name="default", paths=paths, dry_run=True)
            self.assertTrue(tool_res["dry_run"])
            deps_res = install_dependencies("default", ["corefonts", "tahoma"], paths=paths, dry_run=True)
            self.assertIn("corefonts", deps_res["deps"])
            ensure_open_files_limit(524288)

    def test_setup_wizard_deep_doctor_and_logs(self) -> None:
        from mac_tonium.diagnostics import collect_crash_logs, run_deep_doctor
        from mac_tonium.setup_wizard import run_setup, self_update

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            res = run_setup(paths=paths, skip_runtimes=True, skip_steam=True, dry_run=True)
            self.assertEqual(res["status"], "planned")

            upd = self_update(dry_run=True)
            self.assertEqual(upd["status"], "planned")

            checks = run_deep_doctor(mock_profile("apple-silicon"), {}, paths)
            self.assertTrue(any(c["check"] == "permissions" and c["status"] == "ok" for c in checks))

            (paths.logs_dir / "test-game.log").write_text("err:vulkan mvk-error test\n", encoding="utf-8")
            out_log = Path(tmp) / "bundle.log"
            bundle = collect_crash_logs(paths, game_query="test-game", output_path=out_log)
            self.assertEqual(bundle["files"], ["test-game.log"])
            self.assertTrue(out_log.exists())

    def test_shaders_export_import_hud_hdr(self) -> None:
        from mac_tonium.shaders import export_shader_cache, get_game_shader_cache_dir, import_shader_cache
        from mac_tonium.tuning import build_hdr_vsync_env, build_hud_env

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            gdir = get_game_shader_cache_dir("wukong", paths)
            (gdir / "dxvk.bin").write_bytes(b"shader-bytes")

            arc = Path(tmp) / "wukong-shaders.tar.gz"
            exp = export_shader_cache(arc, game_id="wukong", paths=paths)
            self.assertEqual(exp["file_count"], 1)

            paths2 = get_paths(Path(tmp) / "user2").ensure()
            imp = import_shader_cache(arc, paths=paths2)
            self.assertGreaterEqual(imp["imported_entries"], 1)
            self.assertTrue((get_game_shader_cache_dir("wukong", paths2) / "dxvk.bin").exists())

            self.assertEqual(build_hud_env("minimal")["DXVK_HUD"], "fps")
            self.assertIn("frametimes", build_hud_env("full")["DXVK_HUD"])
            hdr = build_hdr_vsync_env(hdr_enabled=True, vsync_mode="off")
            self.assertEqual(hdr["DXMT_HDR"], "1")
            self.assertEqual(hdr["WINE_VSYNC"], "0")

    def test_prefix_move_saves_backup_restore_and_clean(self) -> None:
        from mac_tonium.prefixes import create_prefix, move_prefix
        from mac_tonium.saves import backup_saves, clean_storage, restore_saves

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            pfx = create_prefix("rpg-test", paths=paths)
            save_file = Path(pfx.path) / "drive_c" / "users" / "steamuser" / "Saved Games" / "slot1.sav"
            save_file.parent.mkdir(parents=True, exist_ok=True)
            save_file.write_text("save-data-v1", encoding="utf-8")

            bkp = backup_saves("rpg-test", paths=paths)
            self.assertTrue(Path(bkp["archive"]).exists())

            save_file.write_text("corrupted", encoding="utf-8")
            restore_saves(bkp["archive"], prefix_name="rpg-test", paths=paths)
            self.assertEqual(save_file.read_text(encoding="utf-8"), "save-data-v1")

            ssd_dir = Path(tmp) / "ExternalSSD"
            try:
                mv = move_prefix("rpg-test", ssd_dir, paths=paths)
                self.assertTrue(Path(mv["moved_to"]).exists())
                self.assertTrue(Path(mv["symlink"]).is_symlink())
            except OSError as exc:
                if getattr(exc, "winerror", None) != 1314:
                    raise

            (paths.cache_dir / "old-dl.tar.gz").write_bytes(b"123")
            cln = clean_storage(paths=paths)
            self.assertIn("old-dl.tar.gz", cln["cache_cleaned"])

    def test_installer_helper_and_drag_drop_bundle(self) -> None:
        from mac_tonium.bundler import create_launcher_app_bundle
        from mac_tonium.installer_helper import detect_installer_type, prepare_installer_launch

        with tempfile.TemporaryDirectory() as tmp:
            inno = Path(tmp) / "setup_witcher_gog.exe"
            inno.write_bytes(b"MZ" + b"\x00" * 64 + b"Inno Setup Setup Data (6.0)")
            det = detect_installer_type(inno)
            self.assertEqual(det.installer_type, "gog")
            self.assertIn("/NOCANCEL", det.recommended_args)

            prep = prepare_installer_launch(inno, paths=get_paths(tmp).ensure())
            self.assertEqual(prep["installer"]["installer_type"], "gog")

            app = create_launcher_app_bundle(Path(tmp) / "MAC-TONIUM.app")
            plist = (app / "Contents" / "Info.plist").read_text(encoding="utf-8")
            self.assertIn("CFBundleDocumentTypes", plist)

    def test_recipes_250_plus_pe_cache_and_coop_autofix(self) -> None:
        from mac_tonium.gamedb import get_all_fixes
        from mac_tonium.pe_analyzer import analyze_pe

        fixes = get_all_fixes()
        self.assertGreaterEqual(len(fixes), 250)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            pe_path = Path(tmp) / "Game64.exe"
            pe_path.write_bytes(V24NewFeaturesTests._build_minimal_pe(True, ["d3d11.dll"]))
            cache_file = paths.cache_dir / "pe_cache.json"
            r1 = analyze_pe(pe_path, use_cache=True, cache_file=cache_file)
            r2 = analyze_pe(pe_path, use_cache=True, cache_file=cache_file)
            self.assertTrue(cache_file.exists())
            self.assertEqual(r1.dx_version, r2.dx_version)

            cfg = Config(autofix_coop_net=True)
            plan = build_launch_env(
                prefix_path=Path(tmp) / "pfx",
                profile=mock_profile("apple-silicon"),
                config=cfg,
                runtimes={},
                paths=paths,
            )
            self.assertEqual(plan.dll_overrides.get("winhttp"), "n,b")
            self.assertEqual(plan.dll_overrides.get("dplayx"), "n,b")
            self.assertEqual(plan.env.get("WINEMAC_CAPTURE_CURSOR"), "1")
            self.assertEqual(plan.env.get("WINE_COREAUDIO_LATENCY"), "10")


class V26PerformanceBoostTests(unittest.TestCase):
    def test_fps_boost_env_and_dxvk_gpl_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            plan = build_launch_env(
                prefix_path=Path(tmp) / "pfx",
                profile=mock_profile("apple-silicon"),
                config=Config(fps_boost=True),
                runtimes={"dxvk": RuntimeComponent(id="dxvk", name="DXVK", kind="backend", installed=True, path="/opt/dxvk")},
                requested_backend="dxvk",
                paths=paths,
            )
            self.assertEqual(plan.env.get("WINEDEBUG"), "-all")
            self.assertEqual(plan.env.get("MTL_SHADER_VALIDATION"), "0")
            self.assertEqual(plan.env.get("MTL_DEBUG_LAYER"), "0")
            self.assertEqual(plan.env.get("DXVK_GPLASYNCCACHE"), "1")
            self.assertEqual(plan.env.get("WINE_LARGE_ADDRESS_AWARE"), "1")
            self.assertEqual(plan.env.get("MACTONIUM_FPS_BOOST"), "1")
            self.assertEqual(plan.env.get("MACTONIUM_PREFER_PCORES"), "1")


class V27PerformanceAndUITests(unittest.TestCase):
    def test_hardware_tuned_fps_boost_and_benchmark(self) -> None:
        from mac_tonium.fps_boost import (
            compute_optimal_threads,
            compute_vram_mb,
            get_performance_telemetry,
            run_performance_benchmark,
        )

        prof = mock_profile("apple-silicon")
        self.assertGreaterEqual(compute_optimal_threads(prof), 2)
        self.assertGreaterEqual(compute_vram_mb(prof), 4096)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            plan = build_launch_env(
                prefix_path=Path(tmp) / "pfx",
                profile=prof,
                config=Config(fps_boost=True),
                runtimes={"dxvk": RuntimeComponent(id="dxvk", name="DXVK", kind="backend", installed=True, path="/opt/dxvk")},
                requested_backend="dxvk",
                paths=paths,
            )
            self.assertEqual(plan.env.get("MALLOC_NANO_ZONE"), "1")
            self.assertEqual(plan.env.get("DXVK_NUM_COMPILER_THREADS"), str(compute_optimal_threads(prof)))
            self.assertEqual(plan.env.get("MACTONIUM_VRAM_MB"), str(compute_vram_mb(prof)))

            tel = get_performance_telemetry(prof, paths=paths)
            self.assertEqual(tel["compiler_threads"], compute_optimal_threads(prof))
            bench = run_performance_benchmark(paths=paths)
            self.assertGreaterEqual(bench["recipes_loaded"], 250)
            self.assertEqual(bench["lookup_hits"], 100)

    def test_shader_prewarm_and_prefix_optimize(self) -> None:
        from mac_tonium.prefixes import create_prefix, optimize_prefix
        from mac_tonium.shaders import get_game_shader_cache_dir, prewarm_shader_cache

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            pfx = create_prefix("perf-test", paths=paths)
            tmp_file = Path(pfx.path) / "drive_c" / "windows" / "Temp" / "junk.tmp"
            tmp_file.parent.mkdir(parents=True, exist_ok=True)
            tmp_file.write_bytes(b"x" * 2048)

            opt = optimize_prefix("perf-test", vram_mb=8192, paths=paths)
            self.assertEqual(opt["removed_files"], 1)
            self.assertFalse(tmp_file.exists())
            reg_text = Path(opt["reg_file"]).read_text(encoding="utf-8")
            self.assertIn('"VideoMemorySize"="8192"', reg_text)
            self.assertIn('"csmt"=dword:00000001', reg_text)

            gdir = get_game_shader_cache_dir("witcher3", paths)
            (gdir / "state.dxvk-cache").write_bytes(b"cached-pipeline" * 100)
            warm = prewarm_shader_cache(paths=paths)
            self.assertEqual(warm["files_warmed"], 1)
            self.assertGreater(warm["bytes_warmed"], 0)

    def test_v27_dashboard_and_perf_api_endpoints(self) -> None:
        from mac_tonium import __version__
        from mac_tonium.gui.server import MacToniumAPI

        with tempfile.TemporaryDirectory() as tmp:
            api = MacToniumAPI(mock="apple-silicon", base_dir=Path(tmp))
            code, dash = api.handle_get("/api/dashboard", {})
            self.assertEqual(code, 200)
            self.assertEqual(dash["version"], __version__)
            self.assertIn("telemetry", dash)
            self.assertIn("fixes", dash)

            code, bench = api.handle_post("/api/perf/benchmark", {})
            self.assertEqual(code, 200)
            self.assertGreaterEqual(bench["benchmark"]["recipes_loaded"], 250)

            code, opt = api.handle_post("/api/prefixes/optimize", {"name": "default"})
            self.assertEqual(code, 200)
            self.assertEqual(opt["optimized"]["prefix"], "default")


class V28CS2NativeTests(unittest.TestCase):
    def test_cs2_prepare_config_and_launch_plan(self) -> None:
        from mac_tonium.cs2 import check_cs2_readiness, prepare_cs2_launch

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            cs2_exe = (
                Path(tmp)
                / "Counter-Strike Global Offensive"
                / "game"
                / "bin"
                / "win64"
                / "cs2.exe"
            )
            cs2_exe.parent.mkdir(parents=True, exist_ok=True)
            cs2_exe.write_bytes(b"MZ" + b"\x00" * 64)

            ready = check_cs2_readiness(cs2_path=cs2_exe, paths=paths, mock="apple-silicon")
            self.assertTrue(ready["exe_found"])
            self.assertEqual(ready["recommended_backend"], "dxmt")

            res = prepare_cs2_launch(cs2_path=cs2_exe, offline=True, paths=paths, mock="apple-silicon")
            self.assertIsNotNone(res["cfg_file"])
            self.assertTrue(Path(res["cfg_file"]).exists())
            self.assertIn("fps_max 0", Path(res["cfg_file"]).read_text(encoding="utf-8"))

            plan = res["plan"]
            self.assertEqual(plan["backend"], "dxmt")
            self.assertEqual(plan["env"].get("MACTONIUM_CS2_PROFILE"), "1")
            self.assertEqual(plan["env"].get("SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS"), "0")
            self.assertIn("-dx11", plan["command"])
            self.assertIn("-insecure", plan["command"])

    def test_cs2_api_endpoints(self) -> None:
        from mac_tonium.gui.server import MacToniumAPI

        with tempfile.TemporaryDirectory() as tmp:
            api = MacToniumAPI(mock="hackintosh-amd", base_dir=Path(tmp))
            code, st = api.handle_get("/api/cs2/status", {})
            self.assertEqual(code, 200)
            self.assertEqual(st["cs2"]["recommended_backend"], "dxvk")

            code, prep = api.handle_post("/api/cs2/prepare", {"offline": False})
            self.assertEqual(code, 200)
            self.assertEqual(prep["plan"]["backend"], "dxvk")
            self.assertEqual(prep["plan"]["prefix"]["name"], "cs2")

    def test_cs2_steam_in_prefix_vac_mode(self) -> None:
        from mac_tonium.cs2 import CS2_PREFIX_NAME, prepare_cs2_launch
        from mac_tonium.prefixes import create_prefix

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            pfx = create_prefix(CS2_PREFIX_NAME, paths=paths)
            steam_dir = Path(pfx.path) / "drive_c" / "Program Files (x86)" / "Steam"
            steam_exe = steam_dir / "steam.exe"
            steam_exe.parent.mkdir(parents=True, exist_ok=True)
            steam_exe.write_bytes(b"MZ")
            vdf = steam_dir / "userdata" / "12345" / "config" / "localconfig.vdf"
            vdf.parent.mkdir(parents=True, exist_ok=True)
            vdf.write_text('"UserLocalConfigStore"\n{\n\t"730"\n\t{\n\t}\n}\n', encoding="utf-8")

            res = prepare_cs2_launch(mode="steam", install_deps=True, dry_run_deps=True, paths=paths, mock="apple-silicon")
            self.assertTrue(res["steam_in_prefix_launch"])
            self.assertIn("-applaunch", res["plan"]["command"])
            self.assertIn("730", res["plan"]["command"])
            self.assertEqual(res["plan"]["env"].get("SteamAppId"), "730")
            self.assertEqual(res["plan"]["env"].get("WINEMAC_CAPTURE_CURSOR"), "1")
            self.assertTrue(res["vdf_updated"])
            self.assertIn("-dx11", vdf.read_text(encoding="utf-8"))
            self.assertIsNotNone(res["deps"])


class V29NativeAppTests(unittest.TestCase):
    def test_native_window_source_and_launcher_fallback(self) -> None:
        from unittest.mock import patch
        from mac_tonium.bundler import create_launcher_app_bundle
        from mac_tonium.gui.native_app import SWIFT_NATIVE_WINDOW_SOURCE, launch_native_window

        self.assertIn("WKWebView", SWIFT_NATIVE_WINDOW_SOURCE)
        self.assertIn("NSWindow", SWIFT_NATIVE_WINDOW_SOURCE)

        with patch("mac_tonium.gui.native_app.webbrowser.open") as mock_open:
            backend = launch_native_window("http://127.0.0.1:7788", force_browser=True)
            self.assertEqual(backend, "browser")
            mock_open.assert_called_once_with("http://127.0.0.1:7788")

        with tempfile.TemporaryDirectory() as tmp:
            app = create_launcher_app_bundle(Path(tmp) / "MAC-TONIUM.app")
            launcher_script = (app / "Contents" / "MacOS" / "MAC-TONIUM").read_text(encoding="utf-8")
            self.assertIn("mac-tonium gui", launcher_script)
            self.assertNotIn("mac-tonium gui --open", launcher_script)


class V30LiquidGlassAndFortniteTests(unittest.TestCase):
    def test_liquid_glass_native_host_and_recipes_count(self) -> None:
        from mac_tonium.gamedb import get_all_fixes
        from mac_tonium.gui.native_app import SWIFT_NATIVE_WINDOW_SOURCE

        self.assertIn("NSVisualEffectView", SWIFT_NATIVE_WINDOW_SOURCE)
        self.assertIn("NSGlassEffectView", SWIFT_NATIVE_WINDOW_SOURCE)
        self.assertIn("behindWindow", SWIFT_NATIVE_WINDOW_SOURCE)
        self.assertGreaterEqual(len(get_all_fixes()), 266)

    def test_fortnite_prepare_and_api_endpoints(self) -> None:
        from mac_tonium.fortnite import check_fortnite_readiness, prepare_fortnite_launch
        from mac_tonium.gui.server import MacToniumAPI

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            fn_exe = Path(tmp) / "Fortnite" / "FortniteGame" / "Binaries" / "Win64" / "FortniteClient-Win64-Shipping.exe"
            fn_exe.parent.mkdir(parents=True, exist_ok=True)
            fn_exe.write_bytes(b"MZ" + b"\x00" * 64)

            ready = check_fortnite_readiness(fortnite_path=fn_exe, paths=paths, mock="apple-silicon")
            self.assertTrue(ready["exe_found"])
            self.assertEqual(ready["recommended_backend"], "d3dmetal")
            self.assertEqual(ready["anticheat"]["status"], "blocked")

            res = prepare_fortnite_launch(
                fortnite_path=fn_exe,
                dx11=True,
                install_deps=True,
                dry_run_deps=True,
                paths=paths,
                mock="apple-silicon",
            )
            self.assertTrue(Path(res["cfg_file"]).exists())
            self.assertIn("PreferredRHI=DX11", Path(res["cfg_file"]).read_text(encoding="utf-8"))
            self.assertEqual(res["plan"]["backend"], "dxmt")
            self.assertEqual(res["plan"]["env"].get("MACTONIUM_FORTNITE_NATIVE"), "1")
            self.assertIn("-dx11", res["plan"]["command"])
            self.assertIsNotNone(res["deps"])

            api = MacToniumAPI(mock="apple-silicon", base_dir=Path(tmp))
            code, st = api.handle_get("/api/fortnite/status", {})
            self.assertEqual(code, 200)
            self.assertEqual(st["fortnite"]["prefix_name"], "fortnite")

            code, prep = api.handle_post("/api/fortnite/prepare", {"dx11": False})
            self.assertEqual(code, 200)
            self.assertEqual(prep["plan"]["prefix"]["name"], "fortnite")


class V31EACRuntimeAndCloudTests(unittest.TestCase):
    def test_eac_and_battleye_runtime_env_forwarding(self) -> None:
        from mac_tonium.runtimes import discover_runtimes

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            eac_dir = paths.runtimes_dir / "eac_runtime"
            be_dir = paths.runtimes_dir / "battleye_runtime"
            eac_dir.mkdir(parents=True, exist_ok=True)
            be_dir.mkdir(parents=True, exist_ok=True)

            runtimes = discover_runtimes(paths, Config())
            self.assertTrue(runtimes["eac_runtime"].installed)
            self.assertTrue(runtimes["battleye_runtime"].installed)

            plan = build_launch_env(
                prefix_path=Path(tmp) / "pfx",
                profile=mock_profile("apple-silicon"),
                config=Config(),
                runtimes=runtimes,
                paths=paths,
            )
            self.assertEqual(plan.env.get("PROTON_EAC_RUNTIME"), str(eac_dir))
            self.assertEqual(plan.env.get("PROTON_BATTLEYE_RUNTIME"), str(be_dir))

    def test_fortnite_cloud_mode_and_risk_warning(self) -> None:
        from unittest.mock import patch
        from mac_tonium.fortnite import check_fortnite_readiness, launch_fortnite_cloud

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            ready = check_fortnite_readiness(paths=paths, mock="apple-silicon")
            self.assertIn("EasyAntiCheat", ready["risk_warning"])
            self.assertIn("xbox", ready["cloud_urls"])

            with patch("mac_tonium.gui.native_app.webbrowser.open") as mock_open:
                res = launch_fortnite_cloud(provider="gfn", force_browser=True)
                self.assertEqual(res["provider"], "gfn")
                self.assertEqual(res["window_backend"], "browser")
                mock_open.assert_called_once()


class V32CS2HardeningTests(unittest.TestCase):
    def test_vdf_nested_braces_backup_and_vulkan_no_cfg(self) -> None:
        from mac_tonium.cs2 import CS2_PREFIX_NAME, inject_cs2_steam_launch_options, prepare_cs2_launch
        from mac_tonium.prefixes import create_prefix

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            pfx = create_prefix(CS2_PREFIX_NAME, paths=paths)
            steam_dir = Path(pfx.path) / "drive_c" / "Program Files (x86)" / "Steam"
            vdf = steam_dir / "userdata" / "999" / "config" / "localconfig.vdf"
            vdf.parent.mkdir(parents=True, exist_ok=True)
            vdf.write_text(
                '"UserLocalConfigStore"\n'
                '{\n'
                '\t"Software"\n'
                '\t{\n'
                '\t\t"Valve"\n'
                '\t\t{\n'
                '\t\t\t"Steam"\n'
                '\t\t\t{\n'
                '\t\t\t\t"apps"\n'
                '\t\t\t\t{\n'
                '\t\t\t\t\t"730"\n'
                '\t\t\t\t\t{\n'
                '\t\t\t\t\t\t"cloud"\n'
                '\t\t\t\t\t\t{\n'
                '\t\t\t\t\t\t\t"last_sync_state"\t\t"synchronized"\n'
                '\t\t\t\t\t\t}\n'
                '\t\t\t\t\t\t"LaunchOptions"\t\t"-oldflag"\n'
                '\t\t\t\t\t}\n'
                '\t\t\t\t}\n'
                '\t\t\t}\n'
                '\t\t}\n'
                '\t}\n'
                '}\n',
                encoding="utf-8",
            )

            updated = inject_cs2_steam_launch_options(Path(pfx.path), "-dx11 -novid")
            self.assertEqual(len(updated), 1)
            self.assertTrue(vdf.with_suffix(".vdf.bak").exists())
            new_vdf = vdf.read_text(encoding="utf-8")
            self.assertIn('"-dx11 -novid"', new_vdf)
            self.assertNotIn("-oldflag", new_vdf)
            self.assertIn('"last_sync_state"', new_vdf)

            res = prepare_cs2_launch(use_vulkan=True, write_cfg=False, paths=paths, mock="apple-silicon")
            self.assertEqual(res["plan"]["backend"], "dxvk")
            self.assertIn("-vulkan", res["plan"]["command"])
            self.assertNotIn("+exec", res["plan"]["command"])
            self.assertIsNone(res["cfg_file"])


class V33ReleaseFeaturesTests(unittest.TestCase):
    def test_version_and_30_runtimes_10_libraries(self) -> None:
        from mac_tonium import __version__
        from mac_tonium.runtimes import RUNTIME_MANIFEST, STABILITY_RUNTIMES, discover_runtimes
        from mac_tonium.wine_manager import LIBRARY_CATALOG, SILENT_WINETRICKS_PRESETS

        self.assertGreaterEqual(tuple(int(x) for x in __version__.split(".")), (3, 3, 0))
        self.assertEqual(len(STABILITY_RUNTIMES), 30)
        self.assertGreaterEqual(len(RUNTIME_MANIFEST), 38)
        self.assertEqual(len(SILENT_WINETRICKS_PRESETS), 19)
        for lib in SILENT_WINETRICKS_PRESETS:
            self.assertIn(lib, LIBRARY_CATALOG)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            discovered = discover_runtimes(paths, Config())
            self.assertGreaterEqual(len(discovered), 38)
            self.assertIn("amd_radv_compat", discovered)
            self.assertIn("apple_silicon_pcore_sched", discovered)

    def test_intel_mac_amd_apple_silicon_perf_and_cs2_v33(self) -> None:
        from mac_tonium.cs2 import prepare_cs2_launch
        from mac_tonium.fps_boost import get_performance_telemetry
        from mac_tonium.hardware import detect_system, parse_system_profiler_gpus
        from mac_tonium.launcher import prepare_launch

        sp_json = json.dumps(
            {
                "SPDisplaysDataType": [
                    {"sppci_model": "Intel UHD Graphics 630", "spdisplays_vram_shared": "1536 MB"},
                    {"sppci_model": "AMD Radeon Pro 5600M", "spdisplays_vram": "8 GB"},
                ]
            }
        )
        gpus = parse_system_profiler_gpus(sp_json, os_major=14)
        self.assertEqual(gpus[1].vendor, "amd")
        self.assertEqual(gpus[1].metal_version, "metal3")
        self.assertTrue(gpus[1].is_discrete)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            intel_profile = detect_system(mock="intel-mac")
            plan_intel = prepare_launch("game.exe", paths=paths, profile=intel_profile)
            self.assertEqual(plan_intel.env.get("MACTONIUM_INTEL_MAC_AMD_OPT"), "1")
            self.assertEqual(plan_intel.env.get("MACTONIUM_FRAME_PACING"), "low_latency")

            m3_profile = detect_system(mock="apple-silicon")
            plan_m3 = prepare_launch("game.exe", paths=paths, profile=m3_profile)
            self.assertEqual(plan_m3.env.get("MACTONIUM_APPLE_SILICON_OPT"), "1")
            self.assertEqual(plan_m3.env.get("DXMT_METAL_UNIFIED_MEMORY"), "1")

            telemetry = get_performance_telemetry(m3_profile, paths)
            self.assertEqual(telemetry["frametime_before_ms"], 16.8)
            self.assertEqual(telemetry["frametime_after_ms"], 8.4)
            self.assertEqual(telemetry["fps_gain_estimate"], 40)
            self.assertEqual(telemetry["cs2_fps_gain_estimate"], 14)

            cs2_res = prepare_cs2_launch(paths=paths, mock="apple-silicon")
            self.assertEqual(cs2_res["plan"]["env"].get("MACTONIUM_CS2_ANTI_FREEZE"), "1")
            self.assertEqual(cs2_res["plan"]["env"].get("MACTONIUM_CS2_FPS_GAIN"), "+14 FPS")

    def test_self_update_and_gui_v33_assets(self) -> None:
        from mac_tonium.gui.server import MacToniumAPI, STATIC_DIR
        from mac_tonium.setup_wizard import check_self_update, download_latest_release

        fake_release = {
            "tag_name": "v9.9.0",
            "name": "MAC-TONIUM v9.9.0",
            "body": "Test release",
            "html_url": "https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/tag/v9.9.0",
            "assets": [
                {
                    "name": "MAC-TONIUM-v9.9.0.zip",
                    "browser_download_url": "https://github.com/N1rt0nG1thub/MAC-TONIUM/releases/download/v9.9.0/MAC-TONIUM-v9.9.0.zip",
                }
            ],
        }
        info = check_self_update(release_data=fake_release)
        self.assertTrue(info["update_available"])
        self.assertEqual(info["latest_version"], "9.9.0")

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            dl = download_latest_release(paths=paths, dry_run=True, release_data=fake_release)
            self.assertEqual(dl["status"], "planned")
            self.assertTrue(dl["download_path"].endswith("MAC-TONIUM-v9.9.0.zip"))

            api = MacToniumAPI(mock="apple-silicon", base_dir=Path(tmp))
            code, libs = api.handle_get("/api/libraries", {})
            self.assertEqual(code, 200)
            self.assertEqual(len(libs["libraries"]), 19)

        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        self.assertIn("snowCanvas", html)
        self.assertIn("fpsOverlay", html)
        self.assertIn("sidebarUpdateBtn", html)
        self.assertIn("v3.5.0", html)


class V34GameDoctorAndEcosystemTests(unittest.TestCase):
    def test_game_doctor_crash_anticheat_and_metadata(self) -> None:
        from mac_tonium import __version__
        from mac_tonium.anticheat import ANTICHEAT_SIGNATURES
        from mac_tonium.game_doctor import (
            apply_crash_autofix,
            diagnose_crash,
            fetch_game_metadata,
            inspect_game_executable,
        )

        self.assertEqual(__version__, "3.5.0")
        self.assertIn("ricochet", ANTICHEAT_SIGNATURES)

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            game_dir = Path(tmp) / "MyUnityGame"
            game_dir.mkdir(parents=True)
            exe = game_dir / "game.exe"
            exe.write_bytes(b"MZ" + b"\x00" * 64)
            (game_dir / "UnityPlayer.dll").write_bytes(b"MZ")
            (game_dir / "d3d11.dll").write_bytes(b"MZ")
            (game_dir / "nvapi64.dll").write_bytes(b"MZ")

            info = inspect_game_executable(exe)
            self.assertEqual(info["engine"], "Unity")
            self.assertIn("UnityPlayer.dll", info["neighbor_dlls"])
            self.assertEqual(info["dll_overrides"].get("nvapi64"), "disabled")

            crash = diagnose_crash("err:module:import_dll Library MSVCP140.dll not found", runtime_seconds=5.0)
            self.assertTrue(crash["early_crash"])
            self.assertGreaterEqual(crash["issue_count"], 1)
            self.assertIsNotNone(crash["diagnoses"][0]["one_click"])

            fix = apply_crash_autofix("MISSING_VCRUN", prefix_name="default", paths=paths, dry_run=True)
            self.assertEqual(fix["status"], "planned")

            meta = fetch_game_metadata(exe, online=False)
            self.assertEqual(meta["source"], "local")
            self.assertEqual(meta["title"], "game")

    def test_metalfx_sensors_benchmark_snapshots_and_peripherals(self) -> None:
        from mac_tonium.community import export_mactonium_preset, get_community_recipes, import_mactonium_preset
        from mac_tonium.fps_boost import (
            METALFX_QUALITY_SCALES,
            apply_metalfx_env,
            compute_benchmark_summary,
            get_system_sensors,
        )
        from mac_tonium.gui.server import MacToniumAPI
        from mac_tonium.hardware import detect_system
        from mac_tonium.peripherals import build_mouse_shooter_env, build_sdl_controller_config, list_audio_devices
        from mac_tonium.prefixes import create_prefix, list_prefix_snapshots, restore_prefix_snapshot, snapshot_prefix
        from mac_tonium.shaders import clear_stale_shader_caches, inspect_shader_breakdown

        self.assertEqual(METALFX_QUALITY_SCALES["ultra_quality"], 0.77)
        self.assertEqual(METALFX_QUALITY_SCALES["performance"], 0.50)

        env: dict = {}
        apply_metalfx_env(env, "balanced")
        self.assertEqual(env["MTL_ENABLE_METALFX"], "1")
        self.assertEqual(env["MACTONIUM_METALFX_SCALE"], "0.58")

        sensors = get_system_sensors(detect_system(mock="apple-silicon"))
        self.assertIn("cpu_temp_c", sensors)
        self.assertIn("power_watts", sensors)
        self.assertIn("memory_percent", sensors)

        bench = compute_benchmark_summary([60.0, 62.0, 58.0, 45.0, 61.0])
        self.assertEqual(bench["samples"], 5)
        self.assertGreater(bench["avg_fps"], 50.0)
        self.assertIn("sample,fps,frametime_ms", bench["csv"])

        ctrl = build_sdl_controller_config("dualsense")
        self.assertIn("SDL_GAMECONTROLLERCONFIG", ctrl)
        self.assertGreaterEqual(len(list_audio_devices()), 1)
        self.assertEqual(build_mouse_shooter_env(True)["MACTONIUM_DISABLE_MOUSE_ACCEL"], "1")

        recipes = get_community_recipes("M1")
        self.assertGreaterEqual(len(recipes), 1)
        exported = export_mactonium_preset({"title": "CS2", "backend": "dxmt"})
        imported = import_mactonium_preset(exported)
        self.assertEqual(imported["title"], "CS2")

        with tempfile.TemporaryDirectory() as tmp:
            paths = get_paths(tmp).ensure()
            create_prefix("testsnap", paths=paths)
            snap = snapshot_prefix("testsnap", label="clean", paths=paths)
            snaps = list_prefix_snapshots("testsnap", paths=paths)
            self.assertEqual(len(snaps), 1)
            res_snap = restore_prefix_snapshot("testsnap", snap["snapshot_id"], paths=paths)
            self.assertEqual(res_snap["status"], "restored")

            sh_dir = paths.cache_dir / "shaders" / "g1"
            sh_dir.mkdir(parents=True, exist_ok=True)
            (sh_dir / "corrupt.dxvk-cache").write_bytes(b"")
            bd = inspect_shader_breakdown(paths)
            self.assertEqual(bd["corrupt_files"], 1)
            cleaned = clear_stale_shader_caches(paths=paths)
            self.assertEqual(cleaned["removed_corrupt"], 1)

            api = MacToniumAPI(mock="apple-silicon", base_dir=Path(tmp))
            self.assertEqual(api.handle_get("/api/sensors", {})[0], 200)
            self.assertEqual(api.handle_get("/api/shaders/breakdown", {})[0], 200)
            self.assertEqual(api.handle_get("/api/audio/devices", {})[0], 200)
            self.assertEqual(api.handle_get("/api/community/recipes", {})[0], 200)


if __name__ == "__main__":
    unittest.main()
