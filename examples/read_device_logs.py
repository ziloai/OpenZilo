# SPDX-License-Identifier: MPL-2.0
"""Inspect device log storage and read a diagnostic log chunk."""

from __future__ import annotations

import argparse
import asyncio
import os
from pathlib import Path

import openzilo as sdk


async def main(address: str | None, offset: int, length: int, output: Path | None) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        storage = await sdk.get_log_storage(ring)
        print(f"Log storage: total={storage.total_bytes} bytes, page_size={storage.page_size} bytes")
        if storage.total_bytes == 0:
            print("Log storage is empty.")
            return
        read_len = min(length, max(0, storage.total_bytes - offset))
        if read_len == 0:
            print(f"Offset {offset} is at or beyond total_bytes ({storage.total_bytes}).")
            return
        chunk = await sdk.read_log_chunk(ring, offset=offset, length=read_len)
    finally:
        await ring.disconnect()

    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(chunk)
        print(f"Saved {len(chunk)} bytes to {output}")
    else:
        print(f"Read {len(chunk)} bytes (hex preview): {chunk[:64].hex()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--length", type=int, default=256)
    parser.add_argument("--output", type=Path, default=None, help="Optional binary output file.")
    args = parser.parse_args()
    asyncio.run(main(args.address, args.offset, args.length, args.output))
