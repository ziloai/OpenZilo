# SPDX-License-Identifier: MPL-2.0
"""Consume live PCM frames as they arrive and optionally save one verified WAV.

Decoding runs natively via libopenzilo; no external tools are required.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import wave
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, output: Path | None, batch_frames: int | None) -> None:
    chunks: list[bytes] = []
    channels = 2
    sample_rate = 16000
    ring = await sdk.connect_ring(address=address)
    try:
        async with sdk.open_live_audio_stream(ring, batch_frames=batch_frames) as stream:
            print("Subscribed. Hold the record button; release to finish.", flush=True)
            async for event in stream:
                if isinstance(event, sdk.LiveAudioStart):
                    channels = event.channels
                    sample_rate = event.sample_rate
                    print(f"START: {sample_rate} Hz, {channels} channel(s)")
                elif isinstance(event, sdk.LivePcmFrame):
                    if output is not None:
                        chunks.append(event.data)
                    if event.sample_offset % sample_rate == 0:
                        print(f"PCM: {event.sample_offset / sample_rate:.2f}s", flush=True)
                elif isinstance(event, sdk.LiveAudioEnd):
                    print(
                        f"Verified END: {event.sent_bytes} encoded bytes; "
                        f"{event.dropped_frames} dropped"
                    )
    finally:
        await ring.disconnect()

    if output is not None:
        # Publish only after verified END. Errors or cancellation produce no WAV.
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
    parser.add_argument("--output", type=Path, help="Optional destination WAV path.")
    parser.add_argument(
        "--batch-frames",
        type=int,
        default=None,
        choices=(1, 2, 3, 4),
        help="Override live audio frames per packet (default: auto-negotiate).",
    )
    args = parser.parse_args()
    asyncio.run(main(args.address, args.output, args.batch_frames))
