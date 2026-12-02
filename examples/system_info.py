# SPDX-License-Identifier: MPL-2.0
"""Print system info, firmware capabilities, and BLE RSSI from a ring."""

from __future__ import annotations

import argparse
import asyncio
import os

import openzilo as sdk


async def main(address: str | None) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        info = await sdk.get_system_info(ring)
        caps = await sdk.get_device_capabilities(ring)
        print("System info:", info)
        print(
            "Capabilities:",
            caps.source,
            [f"{f.name}/{f.major}.{f.minor}" for f in caps.features],
        )
        try:
            rssi = await sdk.get_connection_rssi(ring)
            print(f"Connection RSSI: {rssi} dBm")
        except sdk.CompatibilityError:
            print("Connection RSSI: unsupported on this firmware")
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    args = parser.parse_args()
    asyncio.run(main(args.address))
