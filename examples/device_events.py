# SPDX-License-Identifier: MPL-2.0
"""Listen for ring button presses, double-taps, and gesture events."""

from __future__ import annotations

import argparse
import asyncio
import os

import openzilo as sdk


async def main(address: str | None, seconds: float) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        print(f"Listening for ring events for {seconds:.0f}s (press, double-press, double-tap, gesture)...")

        async def watch_single_press() -> None:
            while True:
                ev = await sdk.wait_sensor_key_single_press_event(ring)
                print(f"[key-single]  t={ev.timestamp_ms}ms")

        async def watch_double_press() -> None:
            while True:
                ev = await sdk.wait_sensor_key_double_press_event(ring)
                print(f"[key-double]  t={ev.timestamp_ms}ms")

        async def watch_double_tap() -> None:
            while True:
                ev = await sdk.wait_sensor_double_tap_event(ring)
                print(f"[double-tap]  t={ev.timestamp_ms}ms")

        async def watch_gesture() -> None:
            while True:
                ev = await sdk.wait_sensor_gesture_event(ring)
                print(f"[gesture]     t={ev.timestamp_ms}ms id={ev.gesture_id} ({sdk.sensor_gesture_name(ev.gesture_id)})")

        tasks = [
            asyncio.create_task(watch_single_press()),
            asyncio.create_task(watch_double_press()),
            asyncio.create_task(watch_double_tap()),
            asyncio.create_task(watch_gesture()),
        ]
        try:
            await asyncio.sleep(seconds)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--seconds", type=float, default=30.0)
    args = parser.parse_args()
    asyncio.run(main(args.address, args.seconds))
