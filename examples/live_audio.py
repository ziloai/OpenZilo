# SPDX-License-Identifier: MPL-2.0
"""Receive one button-triggered live recording and save raw + playable files."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, output_dir: Path, batch_frames: int | None) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        recording = await sdk.receive_live_audio_file(
            ring,
            batch_frames=batch_frames,
            on_subscribed=lambda: print("Hold the ring button to record; release to finish."),
        )
    finally:
        await ring.disconnect()

    bundle = sdk.save_audio_bundle(
        file_index=0,
        data=recording.data,
        metadata={"record_time": recording.start.record_time},
        output_dir=output_dir,
    )
    print(f"raw:      {bundle.raw_path}")
    print(f"playable: {bundle.play_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("audio"))
    parser.add_argument(
        "--batch-frames",
        type=int,
        default=None,
        choices=(1, 2, 3, 4),
        help="Override live audio frames per packet (default: auto-negotiate).",
    )
    args = parser.parse_args()
    asyncio.run(main(args.address, args.output_dir, args.batch_frames))
