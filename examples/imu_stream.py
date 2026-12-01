# SPDX-License-Identifier: MPL-2.0
"""Stream raw IMU samples in default 6-axis or optional 3-axis accel-only mode."""

from __future__ import annotations

import argparse
import asyncio
import os

import openzilo as sdk


async def main(address: str | None, seconds: float, accel_only: bool) -> None:
    imu_cfg = sdk.ImuRuntimeConfig.accel_only() if accel_only else None
    ring = await sdk.connect_ring(address=address)
    try:
        start_info = await sdk.start_sensor_report(ring, config=imu_cfg)
        print("IMU started:", start_info)
        try:
            async with asyncio.timeout(seconds):
                while True:
                    batch = await sdk.wait_sensor_data(ring, timeout_s=5.0)
                    first = batch.samples[0]
                    print(
                        f"seq={batch.sequence_start} n={len(batch.samples)} "
                        f"t={first.timestamp_ms}ms "
                        f"accel=({first.accel_x},{first.accel_y},{first.accel_z}) "
                        f"gyro=({first.gyro_x},{first.gyro_y},{first.gyro_z})"
                    )
        except TimeoutError:
            pass
        finally:
            await sdk.stop_sensor_report(ring)
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--seconds", type=float, default=5.0, help="Seconds to stream.")
    parser.add_argument(
        "--accel-only",
        action="store_true",
        help="Use 3-axis accelerometer-only mode (requires compatible firmware).",
    )
    args = parser.parse_args()
    asyncio.run(main(args.address, args.seconds, args.accel_only))
