"""Bounded, read-only PE inspection for local games, including delay imports."""

from __future__ import annotations

import os
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO, List, Optional

MACHINES = {0x14C: "x86", 0x8664: "x64", 0xAA64: "arm64", 0xA641: "arm64ec"}
GRAPHICS = {
    "d3d12.dll": "dx12", "d3d12core.dll": "dx12", "d3d11.dll": "dx11",
    "d3d10.dll": "dx10", "d3d10_1.dll": "dx10", "d3d10core.dll": "dx10",
    "d3d9.dll": "dx9", "d3d8.dll": "dx8", "ddraw.dll": "ddraw",
    "vulkan-1.dll": "vulkan", "opengl32.dll": "opengl",
}
API_FLAGS = {
    "-dx12": "dx12", "-d3d12": "dx12", "-force-d3d12": "dx12",
    "-dx11": "dx11", "-d3d11": "dx11", "-force-d3d11": "dx11",
    "-dx9": "dx9", "-d3d9": "dx9", "-force-d3d9": "dx9",
    "-vulkan": "vulkan", "-force-vulkan": "vulkan",
    "-opengl": "opengl", "-force-glcore": "opengl",
}
VERBS = {
    "vcruntime140.dll": "vcrun2022", "vcruntime140_1.dll": "vcrun2022",
    "msvcp140.dll": "vcrun2022", "msvcp140_1.dll": "vcrun2022",
    "msvcr120.dll": "vcrun2013", "msvcp120.dll": "vcrun2013",
    "msvcr110.dll": "vcrun2012", "msvcp110.dll": "vcrun2012",
    "msvcr100.dll": "vcrun2010", "msvcp100.dll": "vcrun2010",
    "msvcr90.dll": "vcrun2008", "msvcp90.dll": "vcrun2008",
    "d3dcompiler_47.dll": "d3dcompiler_47", "d3dcompiler_43.dll": "d3dcompiler_43",
    "xinput1_3.dll": "xinput", "xaudio2_7.dll": "xact",
    **{f"d3dx9_{i}.dll": "d3dx9" for i in range(24, 44)},
}


@dataclass
class ExecutableInfo:
    architecture: str = "unknown"
    format: str = "unknown"
    graphics_apis: List[str] = field(default_factory=list)
    imports: List[str] = field(default_factory=list)
    winetricks: List[str] = field(default_factory=list)
    engine: Optional[str] = None
    warning: Optional[str] = None


def _read_pe(stream: BinaryIO) -> ExecutableInfo:
    """Read headers and import names only. Never map an entire game into memory."""
    size = os.fstat(stream.fileno()).st_size

    def read(offset: int, count: int) -> bytes:
        if offset < 0 or offset + count > size:
            raise ValueError("truncated PE")
        stream.seek(offset)
        buf = stream.read(count)
        if len(buf) != count:
            raise ValueError("short read")
        return buf

    dos = read(0, 64)
    if dos[:2] != b"MZ":
        raise ValueError("missing MZ")
    pe = struct.unpack_from("<I", dos, 60)[0]
    header = read(pe, 24)
    if header[:2] == b"NE":
        return ExecutableInfo(format="NE", architecture="x16",
                              warning="16-битная программа требует отдельной среды Windows 16-bit.")
    if header[:4] != b"PE\0\0":
        raise ValueError("missing PE")
    machine, count = struct.unpack_from("<HH", header, 4)
    opt_size = struct.unpack_from("<H", header, 20)[0]
    if count > 96 or opt_size > 4096:
        raise ValueError("invalid PE headers")
    opt = read(pe + 24, opt_size)
    magic = struct.unpack_from("<H", opt)[0]
    if magic not in (0x10B, 0x20B):
        raise ValueError("unknown PE type")
    plus = magic == 0x20B
    info = ExecutableInfo(MACHINES.get(machine, "unknown"), "PE32+" if plus else "PE32")
    directory = 112 if plus else 96
    directories = struct.unpack_from("<I", opt, directory - 4)[0]
    headers = struct.unpack_from("<I", opt, 60)[0]
    image_base = struct.unpack_from("<Q" if plus else "<I", opt, 24 if plus else 28)[0]
    sections = read(pe + 24 + opt_size, count * 40)
    ranges = [struct.unpack_from("<III", sections, i * 40 + 12) for i in range(count)]

    def locate(rva: int) -> tuple[int, int]:
        if 0 < rva < headers:
            return rva, min(headers, size) - rva
        for start, raw_size, raw_offset in ranges:
            if start <= rva < start + raw_size:
                delta = rva - start
                offset = raw_offset + delta
                return offset, min(raw_size - delta, size - offset)
        raise ValueError("unmapped RVA")

    # IMAGE_IMPORT_DESCRIPTOR and ImgDelayDescr have different sizes and name fields.
    for index, width, name_field in ((1, 20, 12), (13, 32, 4)):
        if index >= directories or directory + (index + 1) * 8 > len(opt):
            continue
        rva, length = struct.unpack_from("<II", opt, directory + index * 8)
        if not rva:
            continue
        try:
            offset, remaining = locate(rva)
            for i in range(min(length or remaining, remaining, 512 * width) // width):
                desc = read(offset + i * width, width)
                name = struct.unpack_from("<I", desc, name_field)[0]
                if not name:
                    break
                if index == 13 and not desc[0] & 1:
                    name -= image_base  # old delay descriptors use absolute addresses
                pos, available = locate(name)
                if available <= 0:
                    raise ValueError("invalid import name")
                raw, end, _ = read(pos, min(available, 256)).partition(b"\0")
                if end and raw.isascii() and raw:
                    dll = raw.decode("ascii").lower()
                    if dll not in info.imports:
                        info.imports.append(dll)
        except ValueError:
            info.warning = "Не удалось прочитать часть таблицы импорта. Подсказки могут быть неполными."
    return info


def inspect_executable(path: Path) -> ExecutableInfo:
    """Look for graphics APIs and runtime hints, without executing the EXE or its DLLs."""
    try:
        if not path.is_file() or path.suffix.lower() != ".exe":
            return ExecutableInfo()
        with path.open("rb") as stream:
            info = _read_pe(stream)
    except (OSError, ValueError, struct.error):
        return ExecutableInfo(warning="Не удалось прочитать заголовок Windows PE. Проверьте файл игры.")

    # In Unity the EXE is often just a stub. Inspect only this known sidecar,
    # never arbitrary paths obtained from the import table.
    player = path.with_name("UnityPlayer.dll")
    if "unityplayer.dll" in info.imports or player.is_file():
        info.engine = "Unity"
        try:
            if player.is_file():
                with player.open("rb") as stream:
                    library = _read_pe(stream)
                if library.architecture == info.architecture:
                    info.imports.extend(d for d in library.imports if d not in info.imports)
        except (OSError, ValueError, struct.error):
            pass
    elif path.name.lower().endswith(("-win64-shipping.exe", "-win32-shipping.exe")):
        info.engine = "Unreal"
    info.graphics_apis = list(dict.fromkeys(GRAPHICS[d] for d in GRAPHICS if d in info.imports))
    info.winetricks = list(dict.fromkeys(
        VERBS[d] for d in info.imports if d in VERBS and not path.with_name(d).is_file()
    ))
    return info


def graphics_hint(info: ExecutableInfo, args: List[str], prefer_dx12: bool = False) -> Optional[str]:
    """An explicit game switch beats a possibly optional (or delay-loaded) API."""
    for arg in reversed(args):
        if arg.lower() in API_FLAGS:
            return API_FLAGS[arg.lower()]
    apis = info.graphics_apis
    if prefer_dx12 and (not apis or "dx12" in apis):
        return "dx12"
    if "dx11" in apis:
        return "dx11"
    return apis[0] if apis else None
