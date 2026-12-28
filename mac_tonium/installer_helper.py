"""Smart Windows installer runner (Inno Setup, NSIS, GOG) for MAC-TONIUM."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .config import Config, Paths, get_paths
from .hardware import SystemProfile, detect_system
from .launcher import LaunchPlan, execute_launch, prepare_launch


@dataclass
class InstallerProfile:
    """Detected third-party Windows installer type and safe flags."""

    installer_type: str  # "inno" | "nsis" | "gog" | "generic"
    recommended_args: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    notes: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def detect_installer_type(exe_path: str | Path) -> InstallerProfile:
    """Inspect a setup .exe (Inno Setup / NSIS / GOG) to pick anti-hang flags."""
    p = Path(exe_path).expanduser()
    name_low = p.name.lower()
    blob = b""
    if p.is_file():
        try:
            with p.open("rb") as fh:
                blob = fh.read(2 * 1024 * 1024)  # first 2 MB is plenty for signatures
        except OSError:
            pass

    if b"Inno Setup" in blob or b"JR.Inno.Setup" in blob or name_low.startswith("setup_") and "gog" in name_low:
        is_gog = "gog" in name_low or b"GOG.com" in blob
        return InstallerProfile(
            installer_type="gog" if is_gog else "inno",
            recommended_args=["/NOCANCEL", "/NORESTART", "/SP-"],
            env={
                "STAGING_WRITECOPY": "1",
                "MACTONIUM_INSTALLER_MODE": "inno",
                "WINEDLLOVERRIDES": "bass=d;irrklang=d",  # mute repack background music
            },
            notes="Обнаружен Inno Setup / GOG: отключена фоновая музыка репака и перезагрузки.",
        )

    if b"NullsoftInst" in blob or b"NSIS Error" in blob:
        return InstallerProfile(
            installer_type="nsis",
            recommended_args=["/NCRC"],
            env={
                "STAGING_WRITECOPY": "1",
                "MACTONIUM_INSTALLER_MODE": "nsis",
            },
            notes="Обнаружен NSIS-установщик: включён безопасный режим распаковки.",
        )

    return InstallerProfile(
        installer_type="generic",
        recommended_args=[],
        env={"STAGING_WRITECOPY": "1", "MACTONIUM_INSTALLER_MODE": "generic"},
        notes="Универсальный режим установки Windows-инсталлятора.",
    )


def prepare_installer_launch(
    installer_exe: str | Path,
    prefix_name: str = "default",
    silent: bool = False,
    paths: Optional[Paths] = None,
    config: Optional[Config] = None,
    profile: Optional[SystemProfile] = None,
) -> Dict[str, object]:
    """Prepare a safe LaunchPlan for a third-party setup.exe / repack installer."""
    inst = detect_installer_type(installer_exe)
    extra_args = list(inst.recommended_args)
    if silent:
        if inst.installer_type in ("inno", "gog") and "/VERYSILENT" not in extra_args:
            extra_args.append("/VERYSILENT")
        elif inst.installer_type == "nsis" and "/S" not in extra_args:
            extra_args.append("/S")

    plan: LaunchPlan = prepare_launch(
        target=str(installer_exe),
        prefix_name=prefix_name,
        backend="wined3d",
        extra_args=extra_args,
        paths=paths,
        config=config,
        profile=profile or detect_system(),
    )
    plan.env.update(inst.env)
    plan.notes.append(inst.notes)
    return {
        "installer": inst.to_dict(),
        "plan": plan.to_dict(),
        "_launch_plan": plan,
    }


def run_installer(
    installer_exe: str | Path,
    prefix_name: str = "default",
    silent: bool = False,
    dry_run: bool = False,
    paths: Optional[Paths] = None,
) -> Dict[str, object]:
    """Execute a Windows installer with anti-hang tweaks."""
    res = prepare_installer_launch(
        installer_exe=installer_exe,
        prefix_name=prefix_name,
        silent=silent,
        paths=paths,
    )
    plan: LaunchPlan = res.pop("_launch_plan")  # type: ignore[assignment]
    rc = execute_launch(plan, dry_run=dry_run, wait=True)
    res["returncode"] = rc
    res["dry_run"] = dry_run
    return res
