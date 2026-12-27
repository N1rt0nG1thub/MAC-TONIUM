"""Wine/DXVK/DXMT/Metal crash log analyzer & diagnostic report exporter."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __app_name__, __version__
from .config import Config
from .hardware import SystemProfile
from .runtimes import RuntimeComponent


@dataclass
class LogIssue:
    """Single detected issue in a game launch log."""

    code: str
    severity: str  # "critical" | "warning" | "info"
    title: str
    evidence: str
    fix: str

    def to_dict(self) -> Dict[str, str]:
        return asdict(self)


ISSUE_RULES: List[Dict[str, str]] = [
    {
        "code": "MISSING_VCRUN",
        "severity": "critical",
        "pattern": r"(vcruntime140|msvcp140|api-ms-win-crt|ucrtbase).*not found|module.*vcruntime",
        "title": "Отсутствует Visual C++ Redistributable (vcrun2022)",
        "fix": "Установите рантайм в префикс: winetricks vcrun2022",
    },
    {
        "code": "MISSING_D3DCOMPILER",
        "severity": "critical",
        "pattern": r"d3dcompiler_4[37]\.dll.*not found|failed to load d3dcompiler",
        "title": "Отсутствует d3dcompiler_47.dll",
        "fix": "Выполните: winetricks d3dcompiler_47",
    },
    {
        "code": "XAUDIO_FAILURE",
        "severity": "warning",
        "pattern": r"(xaudio2_[789]|x3daudio|xapofx).*fail|coreaudio.*underrun",
        "title": "Проблема со звуком XAudio2 / CoreAudio",
        "fix": "Добавьте override WINEDLLOVERRIDES=xaudio2_7=n,b и установите winetricks xact. Для Hackintosh используйте MACTONIUM_HACKINTOSH_SAFE=on.",
    },
    {
        "code": "DX12_UNSUPPORTED",
        "severity": "critical",
        "pattern": r"d3d12.*not supported|failed to create d3d12 device|dx12.*unavailable",
        "title": "DirectX 12 не поддерживается текущим бэкендом",
        "fix": "На Apple Silicon (macOS 14+) переключитесь на D3DMetal (GPTK). На Hackintosh запускайте DX11-режим игры с DXMT или DXVK.",
    },
    {
        "code": "MOLTENVK_ERROR",
        "severity": "critical",
        "pattern": r"(mvk-error|err:vulkan|vkresult.*error_device_lost|moltenvk.*fail)",
        "title": "Ошибка Vulkan / MoltenVK",
        "fix": "Попробуйте обновить MoltenVK (brew upgrade molten-vk) или переключите игру на DXMT.",
    },
    {
        "code": "ROSETTA_AVX_CRASH",
        "severity": "critical",
        "pattern": r"(illegal instruction|sigill|avx2?.*unsupported|rosetta.*fault)",
        "title": "Сбой из-за инструкций AVX / AVX2",
        "fix": "На Apple Silicon (macOS 15+) включите MACTONIUM_AVX_EMULATE=1 (ROSETTA_ADVERTISE_AVX=1).",
    },
    {
        "code": "VRAM_EXHAUSTED",
        "severity": "warning",
        "pattern": r"(out of video memory|vk_error_out_of_device_memory|e_outofmemory)",
        "title": "Нехватка видеопамяти (VRAM)",
        "fix": "Снизьте текстуры/тени, включите MACTONIUM_FSR=1 и закройте фоновые приложения. На Intel iGPU попробуйте WineD3D.",
    },
    {
        "code": "ANTICHEAT_BLOCK",
        "severity": "critical",
        "pattern": r"(easyanticheat|battleye|vgk\.sys|anticheat.*error|eac.*failed)",
        "title": "Блокировка античита (EAC / BattlEye)",
        "fix": "Ядерные античиты не поддерживаются в Wine на macOS. Используйте оффлайн-режим игры, если он доступен.",
    },
    {
        "code": "SHADER_STUTTER",
        "severity": "info",
        "pattern": r"(compiling pipeline|shader compilation|dxvk.*cache miss)",
        "title": "Компиляция шейдеров (возможны статтеры)",
        "fix": "Подождите прогрева шейдерного кэша (DXVK_ASYNC=1 уже включён в пресете Performance).",
    },
]


def analyze_log_text(log_text: str) -> List[LogIssue]:
    """Scan Wine/DXVK/DXMT/Metal log text and return actionable issue diagnoses."""
    if not log_text:
        return []
    issues: List[LogIssue] = []
    lines = log_text.splitlines()
    for rule in ISSUE_RULES:
        regex = re.compile(rule["pattern"], re.IGNORECASE)
        for line in lines:
            if regex.search(line):
                issues.append(
                    LogIssue(
                        code=rule["code"],
                        severity=rule["severity"],
                        title=rule["title"],
                        evidence=line.strip()[:220],
                        fix=rule["fix"],
                    )
                )
                break
    return issues


def analyze_log_file(path: Path | str) -> List[LogIssue]:
    p = Path(path).expanduser()
    if not p.exists():
        raise FileNotFoundError(f"Файл лога не найден: {p}")
    return analyze_log_text(p.read_text(encoding="utf-8", errors="ignore"))


def build_diagnostic_report(
    profile: SystemProfile,
    runtimes: Dict[str, RuntimeComponent],
    config: Config,
    log_issues: Optional[List[LogIssue]] = None,
) -> Dict[str, Any]:
    """Build a structured compatibility report suitable for sharing/debugging."""
    return {
        "app": __app_name__,
        "version": __version__,
        "system": profile.to_dict(),
        "runtimes": {k: v.to_dict() for k, v in runtimes.items()},
        "config": config.to_dict(),
        "log_issues": [i.to_dict() for i in (log_issues or [])],
    }


def format_report_markdown(report: Dict[str, Any]) -> str:
    """Format a diagnostic report as crisp shareable Markdown."""
    sys_info = report.get("system", {})
    gpu = sys_info.get("primary_gpu") or {}
    lines = [
        f"# {report.get('app', 'MAC-TONIUM')} Diagnostic Report v{report.get('version', '2.1.0')}",
        "",
        "## Система",
        f"- **ОС:** {sys_info.get('os_name')} {sys_info.get('os_version')} ({sys_info.get('arch')})",
        f"- **Платформа:** `{sys_info.get('platform_kind')}`",
        f"- **CPU:** {sys_info.get('cpu_brand')} ({sys_info.get('cpu_cores')} cores)",
        f"- **RAM:** {sys_info.get('memory_gb')} GB",
        f"- **GPU:** {gpu.get('name', '—')} ({gpu.get('metal_version', '—')}, {gpu.get('vram_mb', 0)} MB)",
        f"- **Hackintosh:** {'Да (' + str(sys_info.get('bootloader') or 'EFI') + ')' if sys_info.get('is_hackintosh') else 'Нет'}",
        f"- **Рекомендуемый бэкенд:** `{sys_info.get('recommended_backend', '').upper()}`",
        "",
        "## Runtime-компоненты",
    ]
    for comp in (report.get("runtimes") or {}).values():
        st = "OK" if comp.get("installed") else "MISSING"
        lines.append(f"- [{st}] **{comp.get('name')}** — `{comp.get('path') or '-'}`")

    issues = report.get("log_issues") or []
    if issues:
        lines.extend(["", "## Найденные проблемы лога"])
        for iss in issues:
            lines.append(
                f"- **[{iss.get('severity').upper()}] `{iss.get('code')}` {iss.get('title')}**: {iss.get('fix')}"
            )

    return "\n".join(lines) + "\n"


def export_diagnostic_report(
    output_path: Path | str,
    profile: SystemProfile,
    runtimes: Dict[str, RuntimeComponent],
    config: Config,
    log_issues: Optional[List[LogIssue]] = None,
) -> Path:
    """Write diagnostic report as JSON or Markdown based on file extension."""
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    report = build_diagnostic_report(profile, runtimes, config, log_issues=log_issues)
    if out.suffix.lower() in (".md", ".markdown"):
        out.write_text(format_report_markdown(report), encoding="utf-8")
    else:
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out
