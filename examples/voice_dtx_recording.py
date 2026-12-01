# SPDX-License-Identifier: MPL-2.0
"""Capture mono 16 kbps live voice with optional Opus DTX silence suppression."""

from __future__ import annotations

import argparse
import asyncio
import os
import wave
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, seconds: float, output: Path | None) -> None:
    dur_ms = min(60000, max(1000, int(round(seconds * 1000 / 20) * 20)))
    rec_cfg = sdk.AudioRecordingConfig.mono_voice(
        output=sdk.AudioOutput.LIVE,
        max_duration_ms=dur_ms,
    )
    enc_cfg = sdk.AudioEncoderConfig.voice_dtx()

    chunks: list[bytes] = []
    channels = 1
    sample_rate = 16000
    ring = await sdk.connect_ring(address=address)
    try:
        async with sdk.open_live_audio_stream(ring) as stream:
            try:
                await sdk.start_audio_recording(ring, config=rec_cfg, encoder_config=enc_cfg)
            except sdk.CompatibilityError:
                print("Firmware does not support 0x051E encoder config; continuing without DTX.")
                await sdk.start_audio_recording(ring, config=rec_cfg)

            async for event in stream:
                if isinstance(event, sdk.LiveAudioStart):
                    channels = event.channels
                    sample_rate = event.sample_rate
                    print(f"START: {sample_rate} Hz, {channels}ch")
                elif isinstance(event, sdk.LivePcmFrame):
                    if output is not None:
                        chunks.append(event.data)
                elif isinstance(event, sdk.LiveAudioEnd):
                    print(
                        f"END: {event.sent_bytes} encoded bytes, "
                        f"{event.dropped_frames} dropped frames"
                    )
    finally:
        await ring.disconnect()

    if output is not None and chunks:
        output.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output), "wb") as writer:
            writer.setnchannels(channels)
            writer.setsampwidth(2)
            writer.setframerate(sample_rate)
            writer.writeframes(b"".join(chunks))
        print(f"Saved {output} ({channels}ch, {sample_rate} Hz)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--seconds", type=float, default=6.0)
    parser.add_argument("--output", type=Path, default=None, help="Optional destination WAV.")
    args = parser.parse_args()
    asyncio.run(main(args.address, args.seconds, args.output))
