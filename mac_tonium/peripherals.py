"""Peripherals (v3.4.0): Gamepad SDL mapping, Mouse Raw Input / Accel Off & Audio Device Mixer."""

from __future__ import annotations

import json
import platform
import subprocess
from typing import Any, Dict, List


SDL_CONTROLLER_PRESETS: Dict[str, Dict[str, str]] = {
    "dualsense": {
        "name": "Sony DualSense (PS5)",
        "mapping": "030000004c050000e60c000000010000,PS5 DualSense,a:b1,b:b2,x:b0,y:b3,back:b8,guide:b12,start:b9,leftstick:b10,rightstick:b11,leftshoulder:b4,rightshoulder:b5,dpup:h0.1,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,leftx:a0,lefty:a1,rightx:a2,righty:a5,lefttrigger:a3,righttrigger:a4,platform:Mac OS X,",
    },
    "xbox": {
        "name": "Xbox Series X|S Controller",
        "mapping": "030000005e040000120b000001050000,Xbox Series Controller,a:b0,b:b1,x:b2,y:b3,back:b6,guide:b8,start:b7,leftstick:b9,rightstick:b10,leftshoulder:b4,rightshoulder:b5,dpup:h0.1,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,leftx:a0,lefty:a1,rightx:a3,righty:a4,lefttrigger:a2,righttrigger:a5,platform:Mac OS X,",
    },
    "switch": {
        "name": "Nintendo Switch Pro Controller",
        "mapping": "030000007e0500000920000000020000,Nintendo Switch Pro,a:b1,b:b0,x:b3,y:b2,back:b8,guide:b12,start:b9,leftstick:b10,rightstick:b11,leftshoulder:b4,rightshoulder:b5,dpup:h0.1,dpdown:h0.4,dpleft:h0.8,dpright:h0.2,leftx:a0,lefty:a1,rightx:a2,righty:a3,lefttrigger:b6,righttrigger:b7,platform:Mac OS X,",
    },
}


def build_sdl_controller_config(mode: str) -> Dict[str, str]:
    """Return SDL_GAMECONTROLLERCONFIG & HID flags for the selected controller."""
    key = (mode or "auto").strip().lower()
    preset = SDL_CONTROLLER_PRESETS.get(key)
    if not preset:
        return {"SDL_JOYSTICK_HIDAPI": "1"}
    return {
        "SDL_JOYSTICK_HIDAPI": "1",
        "SDL_GAMECONTROLLERCONFIG": preset["mapping"],
    }


def list_audio_devices() -> List[Dict[str, Any]]:
    """List macOS CoreAudio output devices (with safe fallback on non-macOS hosts)."""
    if platform.system() == "Darwin":
        try:
            out = subprocess.run(
                ["system_profiler", "SPAudioDataType", "-json"],
                capture_output=True,
                text=True,
                timeout=4.0,
                check=False,
            ).stdout
            payload = json.loads(out or "{}")
            devices: List[Dict[str, Any]] = []
            for block in payload.get("SPAudioDataType", []):
                for item in block.get("_items", []):
                    name = item.get("_name")
                    if name:
                        devices.append(
                            {
                                "id": name,
                                "name": name,
                                "sample_rate": item.get("coreaudio_device_srate", 48000),
                                "default": bool(item.get("coreaudio_default_audio_output_device")),
                            }
                        )
            if devices:
                return devices
        except Exception:
            pass

    return [
        {"id": "auto", "name": "Системный вывод по умолчанию", "sample_rate": 48000, "default": True},
        {"id": "macbook-speakers", "name": "MacBook Pro Speakers (CoreAudio)", "sample_rate": 48000, "default": False},
        {"id": "airpods-pro", "name": "AirPods Pro (48 kHz AAC/Spatial)", "sample_rate": 48000, "default": False},
        {"id": "usb-dac", "name": "External USB Audio Interface (44.1 kHz)", "sample_rate": 44100, "default": False},
    ]


def build_mouse_shooter_env(disable_accel: bool = True) -> Dict[str, str]:
    """Return Wine/macOS shooter mouse raw-input environment flags."""
    if not disable_accel:
        return {"MACTONIUM_MOUSE_RAW_INPUT": "0"}
    return {
        "WINEMAC_CAPTURE_CURSOR": "1",
        "MACTONIUM_MOUSE_RAW_INPUT": "1",
        "MACTONIUM_DISABLE_MOUSE_ACCEL": "1",
    }
