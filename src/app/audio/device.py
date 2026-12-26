"""Audio device querying, validation, and diagnostics."""

from typing import Any

from src.app.audio.types import AudioDeviceInfo
from src.app.logging.logger import get_logger

logger = get_logger("app.audio.device")


def list_input_devices() -> list[AudioDeviceInfo]:
    """Discover and return all available audio input hardware devices."""
    try:
        import sounddevice as sd

        devices = sd.query_devices()
        default_input_idx = None
        try:
            default_input_idx = sd.default.device[0]  # default input device index
        except Exception:
            pass

        input_devices: list[AudioDeviceInfo] = []
        if isinstance(devices, dict):
            devices = [devices]

        for idx, dev in enumerate(devices):
            max_inputs = dev.get("max_input_channels", 0)
            if max_inputs > 0:
                input_devices.append(
                    AudioDeviceInfo(
                        index=idx,
                        name=dev.get("name", f"Device {idx}"),
                        max_input_channels=max_inputs,
                        default_sample_rate=float(dev.get("default_samplerate", 16000.0)),
                        is_default=(idx == default_input_idx),
                    )
                )
        return input_devices
    except Exception as exc:
        logger.warning("Failed to query audio devices: %s", exc)
        return []


def get_default_input_device() -> AudioDeviceInfo | None:
    """Return metadata for the system's default audio input device, if available."""
    devices = list_input_devices()
    for dev in devices:
        if dev.is_default:
            return dev
    return devices[0] if devices else None


def validate_input_device(
    device_index: int | None = None,
    sample_rate: int = 16000,
    channels: int = 1,
) -> dict[str, Any]:
    """Test whether a specific audio input device can be opened for capture."""
    try:
        import sounddevice as sd

        sd.check_input_settings(
            device=device_index,
            channels=channels,
            dtype="int16",
            samplerate=sample_rate,
        )
        return {
            "valid": True,
            "device_index": device_index,
            "sample_rate": sample_rate,
            "channels": channels,
            "message": "Input settings supported by device",
        }
    except Exception as exc:
        return {
            "valid": False,
            "device_index": device_index,
            "sample_rate": sample_rate,
            "channels": channels,
            "message": str(exc),
        }
