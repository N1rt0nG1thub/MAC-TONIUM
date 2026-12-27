"""Performance tuning presets, frame caps, and controller profiles."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


VALID_PRESETS = ("balanced", "performance", "competitive", "cinema", "battery", "hackintosh-stable")
VALID_CONTROLLER_MODES = ("auto", "dualsense", "xbox", "switch", "disabled")


@dataclass
class TuningPreset:
    """Pre-tuned gaming & Hackintosh stability profile."""

    id: str
    title: str
    description: str
    fps_limit: int = 0
    msync: bool = True
    esync: bool = True
    fsr_enabled: bool = False
    async_shaders: bool = True
    metal_hud: bool = False
    hackintosh_safe_override: Optional[bool] = None
    env: Dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


TUNING_PRESETS: Dict[str, TuningPreset] = {
    "balanced": TuningPreset(
        id="balanced",
        title="Сбалансированный",
        description="Оптимальный баланс плавности, качества и энергопотребления.",
        fps_limit=0,
        msync=True,
        esync=True,
        fsr_enabled=False,
        async_shaders=True,
        env={
            "MVK_CONFIG_FAST_MATH_ENABLED": "1",
        },
    ),
    "performance": TuningPreset(
        id="performance",
        title="Макс. FPS (Performance)",
        description="FSR/MetalFX upscaling, асинхронная компиляция шейдеров и минимальный overhead.",
        fps_limit=0,
        msync=True,
        esync=True,
        fsr_enabled=True,
        async_shaders=True,
        env={
            "DXVK_ASYNC": "1",
            "MVK_CONFIG_FAST_MATH_ENABLED": "1",
            "MVK_CONFIG_USE_METAL_ARGUMENT_BUFFERS": "1",
            "WINE_FULLSCREEN_FSR_STRENGTH": "2",
        },
    ),
    "competitive": TuningPreset(
        id="competitive",
        title="Киберспорт (Low Latency)",
        description="Минимальная задержка ввода, отключён VSync, принудительный MSync и HUD FPS.",
        fps_limit=0,
        msync=True,
        esync=True,
        fsr_enabled=False,
        async_shaders=True,
        metal_hud=True,
        env={
            "DXVK_ASYNC": "1",
            "MVK_CONFIG_SYNCHRONOUS_QUEUE_SUBMITS": "0",
            "DXVK_CONFIG": "dxgi.syncInterval = 0; d3d9.presentInterval = 0",
        },
    ),
    "cinema": TuningPreset(
        id="cinema",
        title="Кино / Качество (Cinema)",
        description="Стабильные 60 FPS, отключённый FSR и максимальная чёткость на Retina / 4K экранах.",
        fps_limit=60,
        msync=True,
        esync=True,
        fsr_enabled=False,
        async_shaders=True,
        env={
            "DXVK_FRAME_RATE": "60",
            "DXMT_CONFIG": "d3d11.preferredMaxFrameRate=60;",
            "MVK_CONFIG_FAST_MATH_ENABLED": "0",
        },
    ),
    "battery": TuningPreset(
        id="battery",
        title="Батарея / Тихий (MacBook)",
        description="Лимит 60 FPS + FSR для меньшего нагрева и экономии заряда на ноутбуках.",
        fps_limit=60,
        msync=True,
        esync=True,
        fsr_enabled=True,
        async_shaders=True,
        env={
            "DXVK_FRAME_RATE": "60",
            "DXMT_CONFIG": "d3d11.preferredMaxFrameRate=60;",
        },
    ),
    "hackintosh-stable": TuningPreset(
        id="hackintosh-stable",
        title="Hackintosh Стабильный",
        description="Безопасные тайминги аудио AppleALC, отключена shared-memory, защита от фризов.",
        fps_limit=0,
        msync=False,
        esync=True,
        fsr_enabled=False,
        async_shaders=True,
        hackintosh_safe_override=True,
        env={
            "STAGING_SHARED_MEMORY": "0",
            "STAGING_AUDIO_DURATION": "10000",
            "MVK_CONFIG_RESUME_LOST_DEVICE": "1",
            "MVK_CONFIG_DEBUG": "0",
        },
    ),
}


def get_tuning_preset(preset_id: str) -> TuningPreset:
    key = (preset_id or "balanced").strip().lower()
    return TUNING_PRESETS.get(key, TUNING_PRESETS["balanced"])


def list_tuning_presets() -> List[TuningPreset]:
    return list(TUNING_PRESETS.values())


def build_controller_env(mode: str = "auto") -> Dict[str, str]:
    """Configure SDL / Wine HID gamepad compatibility flags."""
    m = (mode or "auto").strip().lower()
    if m == "disabled":
        return {"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS": "0"}

    env = {
        "SDL_JOYSTICK_HIDAPI": "1",
        "SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS": "1",
        "WINE_ENABLE_HIDRAW": "1",
    }
    if m == "dualsense":
        env["SDL_JOYSTICK_HIDAPI_PS5"] = "1"
        env["SDL_JOYSTICK_HIDAPI_PS5_RUMBLE"] = "1"
    elif m == "xbox":
        env["SDL_JOYSTICK_HIDAPI_XBOX"] = "1"
        env["SDL_JOYSTICK_HIDAPI_XBOX_ONE"] = "1"
    elif m == "switch":
        env["SDL_JOYSTICK_HIDAPI_SWITCH"] = "1"
        env["SDL_GAMECONTROLLER_USE_BUTTON_LABELS"] = "1"
    else:  # auto
        env["SDL_JOYSTICK_HIDAPI_PS5"] = "1"
        env["SDL_JOYSTICK_HIDAPI_XBOX"] = "1"
        env["SDL_JOYSTICK_HIDAPI_SWITCH"] = "1"
    return env


def apply_fps_cap_env(env: Dict[str, str], backend: str, fps_limit: int) -> None:
    """Inject backend-specific frame rate limiter if fps_limit > 0."""
    if fps_limit <= 0:
        return
    if backend == "dxvk":
        env["DXVK_FRAME_RATE"] = str(fps_limit)
    elif backend == "dxmt":
        env["DXMT_CONFIG"] = f"d3d11.preferredMaxFrameRate={fps_limit};"
    else:
        env["DXVK_FRAME_RATE"] = str(fps_limit)
