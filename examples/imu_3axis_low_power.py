# SPDX-License-Identifier: MPL-2.0
"""Stream 3-axis accelerometer-only IMU data with the gyroscope powered off."""

from __future__ import annotations

import argparse
import asyncio
import os

import openzilo as sdk


async def main(address: str | None, rate_hz: int, range_g: int, seconds: float) -> None:
    ring = await sdk.connect_ring(address=address)
    try:
        cfg = sdk.ImuRuntimeConfig.accel_only(
            sample_rate_hz=rate_hz,
            accel_range_g=range_g,
        )
        try:
            start_info = await sdk.start_sensor_report(ring, config=cfg)
        except sdk.CompatibilityError as exc:
            print(f"3-axis IMU runtime config is not supported on this firmware: {exc}")
            return

        applied = await sdk.get_imu_runtime_config(ring)
        print(f"Started: {start_info} | applied: accel={applied.accel_mode.name}, gyro={applied.gyro_mode.name}")
        scale_g = 32768.0 / float(start_info.accel_range_g or range_g)
        total = 0
        try:
            async with asyncio.timeout(seconds):
                while True:
                    batch = await sdk.wait_sensor_data(ring, timeout_s=5.0)
                    total += len(batch.samples)
                    s = batch.samples[-1]
                    print(
                        f"seq={batch.sequence_start} n={len(batch.samples)} "
                        f"accel=({s.accel_x / scale_g:+.3f}, {s.accel_y / scale_g:+.3f}, {s.accel_z / scale_g:+.3f}) g"
                    )
        except TimeoutError:
            pass
        finally:
            await sdk.stop_sensor_report(ring)
        print(f"Received {total} 3-axis samples in {seconds:.1f}s.")
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--rate-hz", type=int, default=25, choices=(25, 50, 100))
    parser.add_argument("--range-g", type=int, default=4, choices=(2, 4, 8, 16))
    parser.add_argument("--seconds", type=float, default=5.0)
    args = parser.parse_args()
    asyncio.run(main(args.address, args.rate_hz, args.range_g, args.seconds))
