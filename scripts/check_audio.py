"""Realtime Audio Hardware & Capture Diagnostic Script."""

import asyncio
import sys

from src.app.audio.device import get_default_input_device, list_input_devices, validate_input_device
from src.app.audio.microphone import MicrophoneAudioSource
from src.app.audio.types import AudioFormat, AudioLifecycleState
from src.app.config.settings import get_settings


async def run_audio_diagnostics() -> None:
    """Run and print comprehensive audio device and capture diagnostics."""
    print("=" * 70)
    print("  Real-Time AI Interview Preparation System -- Audio Diagnostic")
    print("=" * 70)

    settings = get_settings()
    format_cfg = AudioFormat(
        sample_rate=settings.audio_sample_rate,
        channels=settings.audio_channels,
        chunk_duration_ms=settings.audio_chunk_duration_ms,
    )

    print("\n[Audio Configuration Target (NVIDIA Riva/Nemotron Standard)]")
    print(f"  Sample Rate:        {format_cfg.sample_rate} Hz")
    print(f"  Channels:           {format_cfg.channels} (Mono)")
    print(
        f"  Bit Depth:          {format_cfg.sample_width * 8}-bit Signed PCM ({format_cfg.encoding})"
    )
    print(f"  Chunk Duration:     {format_cfg.chunk_duration_ms} ms")
    print(f"  Samples Per Chunk:  {format_cfg.samples_per_chunk} samples")
    print(f"  Bytes Per Chunk:    {format_cfg.bytes_per_chunk} bytes")

    print("\n[Device Discovery]")
    devices = list_input_devices()
    if not devices:
        print("  WARNING: No audio input hardware devices found on system!")
    else:
        print(f"  Found {len(devices)} input device(s):")
        for dev in devices:
            default_marker = " [DEFAULT]" if dev.is_default else ""
            print(
                f"    - Device [{dev.index}]: {dev.name} (Max Inputs: {dev.max_input_channels}, Default Rate: {dev.default_sample_rate} Hz){default_marker}"
            )

    default_dev = get_default_input_device()
    target_device_idx = settings.audio_device_index
    if target_device_idx is None and default_dev:
        target_device_idx = default_dev.index

    print("\n[Selected Input Device]")
    if target_device_idx is not None and default_dev:
        print(f"  Selected Index:     {target_device_idx}")
        print(f"  Selected Name:      {default_dev.name}")
        val = validate_input_device(
            device_index=target_device_idx,
            sample_rate=format_cfg.sample_rate,
            channels=format_cfg.channels,
        )
        print(f"  Settings Supported: {val['valid']} ({val['message']})")
    else:
        print("  Selected Device:    None (No input device available)")

    print("\n[Realtime Microphone Capture Validation]")
    if target_device_idx is None:
        print("  Status:             SKIPPED (No audio input hardware available)")
        print("=" * 70)
        return

    mic_source = MicrophoneAudioSource(
        audio_format=format_cfg,
        device_index=target_device_idx,
        queue_maxsize=settings.audio_queue_max_size,
    )

    try:
        print("  Starting microphone capture stream...")
        await mic_source.start()
        print(f"  State:              {mic_source.state.value}")

        frames_received = 0
        total_bytes = 0
        timestamps: list[float] = []

        print("  Capturing audio frames for 1.0 second...")
        # Read frames for approx 1 second (around 20 frames at 50ms each)
        for _ in range(25):
            frame = await mic_source.read_frame(timeout=0.1)
            if frame is not None:
                frames_received += 1
                total_bytes += frame.byte_length
                timestamps.append(frame.captured_at)
            if frames_received >= 20:
                break

        await mic_source.stop()
        print(f"  Final State:        {mic_source.state.value}")
        print(f"  Frames Received:    {frames_received}")
        print(f"  Total Bytes:        {total_bytes} bytes")

        if frames_received > 0:
            avg_interval_ms = (
                ((timestamps[-1] - timestamps[0]) / (frames_received - 1)) * 1000.0
                if frames_received > 1
                else format_cfg.chunk_duration_ms
            )
            print(
                f"  Avg Frame Interval: {avg_interval_ms:.2f} ms (Target: {format_cfg.chunk_duration_ms} ms)"
            )
            print("  Hardware Capture:   SUCCESS (Real audio frames verified)")
        else:
            print(
                "  Hardware Capture:   NO FRAMES (Microphone did not produce audio frames in time)"
            )

    except Exception as exc:
        print(f"  Hardware Capture:   FAILED ({exc})")
        if mic_source.state == AudioLifecycleState.RUNNING:
            await mic_source.stop()

    print("=" * 70)


if __name__ == "__main__":
    try:
        asyncio.run(run_audio_diagnostics())
    except KeyboardInterrupt:
        sys.exit(0)
