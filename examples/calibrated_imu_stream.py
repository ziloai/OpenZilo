# SPDX-License-Identifier: MPL-2.0
"""Read calibrated IMU data in physical units (g and deg/s).

- On firmware advertising ``imu_calibration``, streams device-calibrated samples
  directly with no local profile file required.
- On legacy raw-IMU firmware, loads the matching local software profile created
  by ``openzilo imu-calibrate``.
"""

from __future__ import annotations

import argparse
import asyncio
import os

import openzilo as sdk


async def main(address: str | None, batches: int, accel_only: bool) -> None:
    imu_cfg = sdk.ImuRuntimeConfig.accel_only() if accel_only else None
    ring = await sdk.connect_ring(address=address)
    try:
        async with sdk.open_calibrated_imu_stream(ring, config=imu_cfg) as stream:
            source = "firmware" if stream.profile is None else "local profile"
            print(f"Calibration source: {source} | config: {stream.config}")
            for _ in range(batches):
                batch = await anext(stream)
                for sample in batch.samples:
                    print(
                        f"t={sample.timestamp_ms}ms "
                        f"accel(g)={sample.accel_g} gyro(deg/s)={sample.gyro_dps}"
                    )
    finally:
        await ring.disconnect()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--address",
        default=os.environ.get("OPENZILO_ADDRESS"),
        help="BLE address/UUID (omit to auto-discover).",
    )
    parser.add_argument("--batches", type=int, default=10)
    parser.add_argument(
        "--accel-only",
        action="store_true",
        help="Use 3-axis accelerometer-only mode (requires compatible firmware).",
    )
    args = parser.parse_args()
    if args.batches < 1:
        parser.error("--batches must be positive")
    asyncio.run(main(args.address, args.batches, args.accel_only))
