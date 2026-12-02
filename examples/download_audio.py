# SPDX-License-Identifier: MPL-2.0
"""Download a stored audio recording and save its raw and playable forms."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, file_index: int | None, output_dir: Path, quick: bool) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        count = await sdk.get_audio_file_count(ring)
        if count == 0:
            print("No recordings stored on the ring.")
            return
        index = (count - 1) if file_index is None else file_index
        if not 0 <= index < count:
            raise ValueError(f"file index {index} out of range (stored count: {count})")
        print(f"Downloading file {index} of {count}...")
        info, data = await sdk.download_audio_file(
            ring,
            index,
            quick=quick,
            progress=sdk.ProgressPrinter(prefix=f"Audio #{index}"),
        )
    finally:
        await ring.disconnect()

    bundle = sdk.save_audio_bundle(
        file_index=index,
        data=data,
        metadata={"record_time": info.record_time},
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
    parser.add_argument(
        "--index",
        type=int,
        default=None,
        help="File index to download (defaults to the most recent recording).",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("audio"))
    parser.add_argument("--quick", action="store_true", help="Use quick transfer mode.")
    args = parser.parse_args()
    asyncio.run(main(args.address, args.index, args.output_dir, args.quick))
