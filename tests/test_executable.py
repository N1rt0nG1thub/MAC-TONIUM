"""Synthetic PE fixtures. No game files, Wine binaries or network access needed."""

from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from mac_tonium.executable import graphics_hint, inspect_executable
from mac_tonium.hardware import mock_profile
from mac_tonium.backends import build_launch_env, select_backend
from mac_tonium.config import Config, get_paths
from mac_tonium.launcher import prepare_launch
from mac_tonium.runtimes import RuntimeComponent, discover_runtimes


def make_pe(path: Path, imports=(), delayed=(), machine=0x8664, use_va=False) -> Path:
    """One mapped section whose file offset differs from its virtual address."""
    plus = machine != 0x14C
    data = bytearray(4096)
    data[:2] = b"MZ"
    struct.pack_into("<I", data, 60, 128)
    opt = 152
    size = 240 if plus else 224
    struct.pack_into("<4sHH12xHH", data, 128, b"PE\0\0", machine, 1, size, 2)
    struct.pack_into("<H", data, opt, 0x20B if plus else 0x10B)
    struct.pack_into("<I", data, opt + (24 if plus else 28), 0x400000)
    struct.pack_into("<I", data, opt + 60, 512)
    directory = opt + (112 if plus else 96)
    struct.pack_into("<I", data, directory - 4, 16)
    struct.pack_into("<8sIIII", data, opt + size, b".rdata", 3584, 0x2000, 3584, 512)
    cursor = 2048
    for names, slot, offset, size, field in ((imports, 1, 512, 20, 12), (delayed, 13, 1024, 32, 4)):
        if names:
            struct.pack_into("<II", data, directory + 8 * slot, offset + 0x1E00, (len(names) + 1) * size)
        for name in names:
            encoded = name.encode("ascii") + b"\0"
            data[cursor:cursor + len(encoded)] = encoded
            base = 0x400000 if use_va and slot == 13 else 0
            struct.pack_into("<I", data, offset, 0 if base else 1)
            struct.pack_into("<I", data, offset + field, cursor + 0x1E00 + base)
            offset += size
            cursor += len(encoded)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def runtimes(*names):
    return {k: RuntimeComponent(k, k, "backend", installed=True) for k in names}


class ExecutableTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "Outside database.exe"
        self.paths = get_paths(self.root / "data")
        self.mac = mock_profile("apple-silicon")

    def test_64_bit_with_optional_dx12(self):
        make_pe(self.path, ["D3D11.dll", "MSVCP140.dll"], ["D3D12.dll", "VCRUNTIME140.dll"])
        info = inspect_executable(self.path)
        self.assertEqual((info.format, info.architecture), ("PE32+", "x64"))
        self.assertEqual(info.graphics_apis, ["dx12", "dx11"])
        self.assertEqual(info.winetricks, ["vcrun2022"])
        self.assertEqual(graphics_hint(info, []), "dx11")
        self.assertEqual(graphics_hint(info, ["-DX12"]), "dx12")
        self.assertEqual(graphics_hint(info, ["-DX12", "-vulkan"]), "vulkan")

    def test_32_bit_old_delay_descriptor(self):
        make_pe(self.path, ["d3dx9_43.dll"], ["d3d9.dll", "xaudio2_7.dll"], 0x14C, use_va=True)
        self.path.with_name("xaudio2_7.dll").touch()
        info = inspect_executable(self.path)
        self.assertEqual((info.format, info.architecture), ("PE32", "x86"))
        self.assertEqual(info.graphics_apis, ["dx9"])
        self.assertEqual(info.winetricks, ["d3dx9"])
        plan = prepare_launch(str(self.path), profile=self.mac, paths=self.paths, runtimes=runtimes("dxvk"))
        self.assertIsNone(plan.matched_fix)
        self.assertEqual(plan.backend, "dxvk")
        self.assertTrue(any("WoW64" in n for n in plan.notes))

    def test_unity_uses_matching_player(self):
        make_pe(self.path, ["UnityPlayer.dll"])
        player = make_pe(self.path.with_name("UnityPlayer.dll"), ["D3D11.DLL"])
        info = inspect_executable(self.path)
        self.assertEqual(info.engine, "Unity")
        self.assertEqual(info.graphics_apis, ["dx11"])
        make_pe(player, ["d3d9.dll"], machine=0x14C)
        self.assertEqual(inspect_executable(self.path).graphics_apis, [])

    def test_bad_headers_and_rvas_are_bounded(self):
        for content in (b"", b"MZ", b"MZ" + bytes(58) + b"\xff" * 4, b"MZ" + bytes(99)):
            self.path.write_bytes(content)
            self.assertTrue(inspect_executable(self.path).warning)
        data = bytearray(make_pe(self.path, ["d3d11.dll"]).read_bytes())
        struct.pack_into("<I", data, 512 + 12, 0xFFFFFFFF)
        self.path.write_bytes(data)
        info = inspect_executable(self.path)
        self.assertTrue(info.warning)
        self.assertFalse(info.graphics_apis)
        self.assertEqual(info.architecture, "x64")
        struct.pack_into("<H", data, 134, 0xFFFF)
        self.path.write_bytes(data)
        self.assertTrue(inspect_executable(self.path).warning)

    def test_api_selection_without_database(self):
        engines = runtimes("dxmt", "dxvk", "d3dmetal", "moltenvk")
        for dll, expected in (("d3d12", "d3dmetal"), ("d3d11", "dxmt"), ("d3d10_1", "dxmt"),
                              ("d3d9", "dxvk"), ("ddraw", "wined3d"), ("d3d8", "wined3d"),
                              ("opengl32", "wine"), ("vulkan-1", "wine")):
            with self.subTest(dll=dll):
                make_pe(self.path, [dll + ".dll"])
                plan = prepare_launch(str(self.path), paths=self.paths, profile=self.mac, runtimes=engines)
                self.assertEqual(plan.backend, expected)
                if expected == "wine":
                    self.assertNotIn("WINEDLLOVERRIDES", plan.env)
        self.assertFalse(self.paths.data_dir.exists())

    def test_dx12_does_not_invent_a_dx11_mode(self):
        make_pe(self.path, ["d3d12.dll"])
        for platform in ("hackintosh-amd", "hackintosh-intel", "intel-mac", "apple-silicon"):
            with self.subTest(platform=platform):
                plan = prepare_launch(str(self.path), paths=self.paths, profile=mock_profile(platform),
                                      runtimes=runtimes("dxvk", "dxmt"))
                self.assertEqual(plan.backend, "wine")
                self.assertEqual(plan.alternatives, [])
                self.assertNotIn("WINEDLLOVERRIDES", plan.env)
                self.assertTrue(any("DirectX 12" in warning for warning in plan.warnings))
                self.assertNotIn("-dx11", plan.command)

    def test_forced_backend_and_unsupported_32_bit_metal(self):
        engines = runtimes("d3dmetal", "dxmt", "dxvk")
        self.assertEqual(select_backend("dxvk", self.mac, engines, api="dx11")[0], "dxvk")
        backend, _, warnings = select_backend("d3dmetal", self.mac, engines, architecture="x86")
        self.assertNotEqual(backend, "d3dmetal")
        self.assertTrue(warnings)
        with self.assertRaises(ValueError):
            select_backend("fake-backend", self.mac, engines)

    def test_builtin_architecture_layout_and_merged_path(self):
        package = self.paths.runtimes_dir / "dxmt" / "v0.81"
        for dll in ("d3d11", "dxgi", "winemetal"):
            make_pe(package / "x86_64-windows" / (dll + ".dll"))
        (package / "x86_64-unix").mkdir()
        (package / "x86_64-unix" / "winemetal.so").touch()
        engine = discover_runtimes(self.paths)["dxmt"]
        self.assertTrue(engine.installed)
        self.assertEqual(engine.path, str(package))
        self.assertEqual(engine.libraries["x64"], ["d3d11", "dxgi", "winemetal"])
        engines = {"dxmt": engine}
        plan = build_launch_env(self.root, self.mac, Config(), engines, api="dx11", architecture="x64",
                                base_env={"WINEDLLPATH": "/existing", "WINEDLLOVERRIDES": "dxgi=n"})
        self.assertEqual(plan.env["WINEDLLPATH_PREPEND"], str(package))
        self.assertEqual(plan.env["WINEDLLPATH"], str(package) + ":/existing")
        self.assertEqual(plan.dll_overrides["d3d11"], "b")
        self.assertEqual(plan.dll_overrides["dxgi"], "n")
        self.assertNotIn("d3d10core", plan.dll_overrides)
        self.assertEqual(select_backend("auto", self.mac, engines, api="dx11", architecture="x86")[0],
                         "wined3d")

    def test_partial_dxvk_release_cannot_run_dx9(self):
        make_pe(self.paths.runtimes_dir / "dxvk" / "x64" / "d3d11.dll")
        engines = {"dxvk": discover_runtimes(self.paths)["dxvk"]}
        chosen = select_backend("auto", self.mac, engines, api="dx9", architecture="x64")[0]
        self.assertEqual(chosen, "wined3d")

    def test_avx_and_safety_precedence(self):
        self.mac.os_major = 14
        env = build_launch_env(self.root, self.mac, Config(), {}, base_env={}).env
        self.assertNotIn("ROSETTA_ADVERTISE_AVX", env)
        env = build_launch_env(self.root, mock_profile("hackintosh-amd"), Config(), {},
                               game_env={"ROSETTA_ADVERTISE_AVX": "1", "D3DMETAL_ENABLED": "1",
                                         "WINEPREFIX": "/wrong"}, base_env={}).env
        self.assertEqual(env["ROSETTA_ADVERTISE_AVX"], "0")
        self.assertEqual(env["D3DMETAL_ENABLED"], "0")
        self.assertEqual(env["WINEPREFIX"], str(self.root))
