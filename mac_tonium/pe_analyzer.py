"""Pure-Python PE/COFF header & Import Directory analyzer for unknown Windows .exe files.

Inspects DOS/PE headers, OptionalHeader magic (32-bit vs 64-bit), and the
IMAGE_DIRECTORY_ENTRY_IMPORT table in milliseconds without external packages.
Automatically infers DirectX version, game engine, optimal translation backend,
and required winetricks dependencies (vcrun2019, d3dcompiler_47, d3dx9).
"""

from __future__ import annotations

import hashlib
import json
import struct
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import get_paths


IMAGE_DOS_SIGNATURE = 0x5A4D  # "MZ"
IMAGE_NT_SIGNATURE = 0x00004550  # "PE\0\0"
IMAGE_NT_OPTIONAL_HDR32_MAGIC = 0x10B
IMAGE_NT_OPTIONAL_HDR64_MAGIC = 0x20B
IMAGE_DIRECTORY_ENTRY_IMPORT = 1


@dataclass
class PEAnalysis:
    """Result of parsing a Windows Portable Executable (.exe / .dll)."""

    is_valid_pe: bool = False
    arch: str = "unknown"  # "64-bit" | "32-bit" | "unknown"
    machine: int = 0
    imports: List[str] = field(default_factory=list)
    dx_version: str = "unknown"  # "dx12" | "dx11" | "dx9" | "opengl" | "vulkan" | "unknown"
    recommended_backend: str = "dxmt"
    hackintosh_backend: str = "dxvk"
    detected_engine: Optional[str] = None
    required_winetricks: List[str] = field(default_factory=list)
    auto_dll_overrides: Dict[str, str] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PEAnalysis":
        known = {f.name for f in cls.__dataclass_fields__.values()}
        return cls(**{k: v for k, v in data.items() if k in known})


def _rva_to_offset(rva: int, sections: List[Tuple[int, int, int, int]]) -> Optional[int]:
    """Convert an RVA to a raw file offset using COFF section headers."""
    if rva == 0:
        return None
    for virt_addr, virt_size, raw_ptr, raw_size in sections:
        span = max(virt_size, raw_size)
        if virt_addr <= rva < virt_addr + span:
            return raw_ptr + (rva - virt_addr)
    return None


def _read_c_string(data: bytes, offset: int, max_len: int = 256) -> str:
    if offset < 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset, min(len(data), offset + max_len))
    if end == -1:
        end = min(len(data), offset + max_len)
    return data[offset:end].decode("ascii", errors="ignore").strip()


def _load_pe_cache(cache_path: Path) -> Dict[str, Any]:
    if not cache_path.exists():
        return {}
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_pe_cache(cache_path: Path, cache: Dict[str, Any]) -> None:
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(cache, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass


def analyze_pe(
    exe_path: str | Path,
    use_cache: bool = True,
    cache_file: Optional[Path] = None,
) -> PEAnalysis:
    """Parse PE headers & Import Directory from a Windows .exe in pure Python (with SHA-256/mtime cache)."""
    path = Path(exe_path).expanduser()
    if not path.is_file():
        return PEAnalysis()

    try:
        st = path.stat()
        data = path.read_bytes()
    except OSError:
        return PEAnalysis()

    resolved_cache = cache_file or (get_paths().cache_dir / "pe_cache.json")
    file_key = str(path.resolve())
    file_sha = hashlib.sha256(data).hexdigest() if use_cache else ""
    if use_cache:
        cache = _load_pe_cache(resolved_cache)
        cached = cache.get(file_key)
        if (
            isinstance(cached, dict)
            and cached.get("sha256") == file_sha
            and cached.get("mtime") == st.st_mtime
            and isinstance(cached.get("result"), dict)
        ):
            return PEAnalysis.from_dict(cached["result"])

    if len(data) < 0x40:
        return PEAnalysis()

    dos_magic = struct.unpack_from("<H", data, 0)[0]
    if dos_magic != IMAGE_DOS_SIGNATURE:
        return PEAnalysis()

    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if e_lfanew + 24 > len(data):
        return PEAnalysis()

    pe_sig = struct.unpack_from("<I", data, e_lfanew)[0]
    if pe_sig != IMAGE_NT_SIGNATURE:
        return PEAnalysis()

    coff_offset = e_lfanew + 4
    machine, num_sections, _, _, _, opt_header_size, _ = struct.unpack_from(
        "<HHIIIHH", data, coff_offset
    )

    opt_offset = coff_offset + 20
    if opt_offset + 2 > len(data):
        return PEAnalysis()

    opt_magic = struct.unpack_from("<H", data, opt_offset)[0]
    if opt_magic == IMAGE_NT_OPTIONAL_HDR64_MAGIC:
        arch = "64-bit"
        data_dir_offset = opt_offset + 112
        num_rva_offset = opt_offset + 108
    elif opt_magic == IMAGE_NT_OPTIONAL_HDR32_MAGIC:
        arch = "32-bit"
        data_dir_offset = opt_offset + 96
        num_rva_offset = opt_offset + 92
    else:
        return PEAnalysis(is_valid_pe=True, arch="unknown", machine=machine)

    sections_offset = opt_offset + opt_header_size
    sections: List[Tuple[int, int, int, int]] = []
    for idx in range(num_sections):
        sec_off = sections_offset + idx * 40
        if sec_off + 40 > len(data):
            break
        virt_size, virt_addr, raw_size, raw_ptr = struct.unpack_from("<IIII", data, sec_off + 8)
        sections.append((virt_addr, virt_size, raw_ptr, raw_size))

    imports: List[str] = []
    if num_rva_offset + 4 <= len(data):
        num_rva = struct.unpack_from("<I", data, num_rva_offset)[0]
        if num_rva > IMAGE_DIRECTORY_ENTRY_IMPORT:
            imp_dir_off = data_dir_offset + IMAGE_DIRECTORY_ENTRY_IMPORT * 8
            if imp_dir_off + 8 <= len(data):
                imp_rva, imp_size = struct.unpack_from("<II", data, imp_dir_off)
                imp_file_off = _rva_to_offset(imp_rva, sections)
                if imp_file_off is not None and imp_size > 0:
                    cursor = imp_file_off
                    while cursor + 20 <= len(data):
                        ilt_rva, ts, fwd, name_rva, iat_rva = struct.unpack_from("<IIIII", data, cursor)
                        if ilt_rva == 0 and ts == 0 and fwd == 0 and name_rva == 0 and iat_rva == 0:
                            break
                        name_off = _rva_to_offset(name_rva, sections)
                        if name_off is not None:
                            dll_name = _read_c_string(data, name_off).lower()
                            if dll_name and dll_name not in imports:
                                imports.append(dll_name)
                        cursor += 20

    result = _classify_pe_imports(arch=arch, machine=machine, imports=imports, exe_name=path.name.lower())
    if use_cache:
        cache = _load_pe_cache(resolved_cache)
        cache[file_key] = {"sha256": file_sha, "mtime": st.st_mtime, "size": st.st_size, "result": result.to_dict()}
        _save_pe_cache(resolved_cache, cache)
    return result


def _classify_pe_imports(
    arch: str,
    machine: int,
    imports: List[str],
    exe_name: str = "",
) -> PEAnalysis:
    imp_set = set(imports)
    notes: List[str] = [f"PE-анализ: {arch}, импортов DLL: {len(imports)}."]

    # Engine detection from PE imports
    detected_engine: Optional[str] = None
    if "unityplayer.dll" in imp_set:
        detected_engine = "Unity"
    elif any(k in imp_set for k in ("engine2.dll", "tier0.dll", "vstdlib.dll")):
        detected_engine = "Source 2" if "engine2.dll" in imp_set else "Source"
    elif "-win64-shipping.exe" in exe_name or any(i.startswith("ue4") or i.startswith("unreal") for i in imp_set):
        detected_engine = "Unreal Engine"

    # DirectX / Graphics API detection
    dx_version = "dx11"
    recommended_backend = "dxmt"
    hackintosh_backend = "dxvk"

    if any(d in imp_set for d in ("d3d12.dll", "d3d12core.dll")):
        dx_version = "dx12"
        recommended_backend = "d3dmetal"
        hackintosh_backend = "dxvk"
        notes.append("PE Import: обнаружен d3d12.dll → выбран D3DMetal (DirectX 12).")
    elif any(d in imp_set for d in ("d3d11.dll", "d3d10.dll", "d3d10_1.dll", "dxgi.dll")):
        dx_version = "dx11"
        recommended_backend = "dxmt"
        hackintosh_backend = "dxmt"
        notes.append("PE Import: обнаружен d3d11.dll/dxgi.dll → выбран DXMT (DirectX 11).")
    elif "d3d9.dll" in imp_set or any(i.startswith("d3dx9") for i in imp_set):
        dx_version = "dx9"
        recommended_backend = "dxvk"
        hackintosh_backend = "dxvk"
        notes.append("PE Import: обнаружен d3d9.dll → выбран DXVK-macOS (DirectX 9).")
    elif "vulkan-1.dll" in imp_set:
        dx_version = "vulkan"
        recommended_backend = "dxvk"
        hackintosh_backend = "dxvk"
        notes.append("PE Import: обнаружен vulkan-1.dll → трансляция через MoltenVK.")
    elif "opengl32.dll" in imp_set:
        dx_version = "opengl"
        recommended_backend = "wined3d"
        hackintosh_backend = "wined3d"
        notes.append("PE Import: обнаружен opengl32.dll → WineD3D/OpenGL.")

    # Auto-detect required winetricks & DLL overrides
    required_winetricks: List[str] = []
    auto_dll_overrides: Dict[str, str] = {}

    if any(d in imp_set for d in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll")):
        required_winetricks.append("vcrun2019")
        notes.append("PE Import: требуется Visual C++ Runtime → автоназначен vcrun2019.")

    if any(d.startswith("d3dcompiler_47") for d in imp_set):
        required_winetricks.append("d3dcompiler_47")
        auto_dll_overrides["d3dcompiler_47"] = "n,b"
        notes.append("PE Import: требуется d3dcompiler_47.dll → автоназначен d3dcompiler_47.")

    if any(d.startswith("d3dx9") for d in imp_set):
        required_winetricks.append("d3dx9")

    return PEAnalysis(
        is_valid_pe=True,
        arch=arch,
        machine=machine,
        imports=imports,
        dx_version=dx_version,
        recommended_backend=recommended_backend,
        hackintosh_backend=hackintosh_backend,
        detected_engine=detected_engine,
        required_winetricks=required_winetricks,
        auto_dll_overrides=auto_dll_overrides,
        notes=notes,
    )
