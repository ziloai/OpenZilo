# SPDX-License-Identifier: MPL-2.0
"""Remotely start a live recording with a complete Flash backup."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, seconds: float, output: Path) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        rec_cfg = sdk.AudioRecordingConfig.stereo(
            output=sdk.AudioOutput.LIVE_AND_FLASH,
            disconnect_policy=sdk.AudioDisconnectPolicy.CONTINUE_SAVING,
            max_duration_ms=min(60000, max(1000, int(round(seconds * 1000 / 20) * 20) + 5000)),
        )
        session: int | None = None
        stopped = False
        stopper: asyncio.Task[None] | None = None

        async def stop_later() -> None:
            nonlocal stopped
            await asyncio.sleep(seconds)
            if session is not None and not stopped:
                stopped = True
                await sdk.stop_audio_recording(ring, session)

        async def on_subscribed() -> None:
            nonlocal session, stopper
            session = await sdk.start_audio_recording(ring, config=rec_cfg)
            stopper = asyncio.create_task(stop_later())

        try:
            recording = await sdk.receive_live_audio_file(ring, on_subscribed=on_subscribed)
            if stopper is not None:
                await stopper
            assert session is not None
            status = await sdk.wait_audio_recording_finished(ring, session)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(recording.data)
            print(f"session={session}, saved flash file={status.file_index}, live={output}")
        finally:
            if stopper is not None and not stopper.done():
                stopper.cancel()
                await asyncio.gather(stopper, return_exceptions=True)
            if session is not None and not stopped and ring.is_connected:
                await sdk.stop_audio_recording(ring, session)
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--seconds", type=float, default=5.0, help="Recording duration in seconds.")
    parser.add_argument("--output", type=Path, default=Path("remote.op2c"))
    args = parser.parse_args()
    asyncio.run(main(args.address, args.seconds, args.output))
