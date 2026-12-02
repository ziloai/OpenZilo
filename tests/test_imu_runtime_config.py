# SPDX-License-Identifier: MPL-2.0
import struct
import unittest

import openzilo
from openzilo import (
    CompatibilityError,
    DeviceCapabilities,
    FeatureVersion,
    ImuAxisMode,
    ImuRuntimeConfig,
    Packet,
    get_imu_runtime_config,
    open_calibrated_imu_stream,
    set_imu_runtime_config,
    start_sensor_report,
)
from openzilo._protocol import SensorCommand


class _FakeClient:
    def __init__(self, *, capabilities=None, responses=None, data_packets=None):
        self.capabilities = capabilities
        self.responses = list(responses or [])
        self.data_packets = list(data_packets or [])
        self.requests = []
        self._connection_token = object()
        self._software_imu_stream_active = False

    def _drain_queue(self, _command):
        return None

    async def wait_for_command(self, command, *, timeout_s=None):
        del timeout_s
        if not self.data_packets:
            raise AssertionError(f"Unexpected wait_for_command: 0x{int(command):04X}")
        return self.data_packets.pop(0)

    async def request(self, command, response_command, body=b"", *, timeout_s=None):
        self.requests.append((int(command), int(response_command), bytes(body), timeout_s))
        if not self.responses:
            raise AssertionError(f"Unexpected request: 0x{int(command):04X}")
        return self.responses.pop(0)


def _pack_config_resp(
    *,
    error_code=0,
    version=1,
    sensor_type=2,
    sample_rate_hz=100,
    accel_range_g=16,
    gyro_range_dps=2000,
    accel_mode=3,
    gyro_mode=3,
    accel_bw=6,
    gyro_bw=6,
    watermark=32,
    flags=0x02,
):
    body = struct.pack(
        ">HBBHHHBBBBBB",
        error_code,
        version,
        sensor_type,
        sample_rate_hz,
        accel_range_g,
        gyro_range_dps,
        accel_mode,
        gyro_mode,
        accel_bw,
        gyro_bw,
        watermark,
        flags,
    )
    return Packet(command=int(SensorCommand.SET_CONFIG_RESP), body=body)


def _caps(*features):
    return DeviceCapabilities(
        source="device",
        firmware_version="V2.001.0002.0003",
        model="Open Zilo",
        features=tuple(features),
    )


class ImuRuntimeConfigTests(unittest.IsolatedAsyncioTestCase):
    def test_public_exports_and_accel_only_preset(self):
        for name in (
            "ImuAxisMode",
            "ImuRuntimeConfig",
            "get_imu_runtime_config",
            "set_imu_runtime_config",
        ):
            self.assertIn(name, openzilo.__all__)
            self.assertTrue(hasattr(openzilo, name))

        preset = ImuRuntimeConfig.accel_only()
        self.assertEqual(preset.sample_rate_hz, 25)
        self.assertEqual(preset.accel_range_g, 4)
        self.assertEqual(preset.accel_mode, ImuAxisMode.LOW_POWER)
        self.assertEqual(preset.gyro_mode, ImuAxisMode.OFF)
        self.assertFalse(preset.hires_fifo)
        self.assertTrue(preset.auto_zero_bias)

    async def test_get_and_set_roundtrip_flags(self):
        caps = _caps(FeatureVersion(name="imu_calibration", major=1, minor=0))
        cfg = ImuRuntimeConfig(
            sample_rate_hz=50,
            accel_range_g=8,
            gyro_range_dps=2000,
            accel_mode=ImuAxisMode.LOW_POWER,
            gyro_mode=ImuAxisMode.OFF,
            accel_filter_bw=6,
            gyro_filter_bw=6,
            fifo_watermark=25,
            disable_temp=True,
            hires_fifo=False,
            auto_zero_bias=False,
        )
        resp = _pack_config_resp(
            sample_rate_hz=50,
            accel_range_g=8,
            gyro_range_dps=2000,
            accel_mode=2,
            gyro_mode=0,
            watermark=25,
            flags=0x01 | 0x04,  # TEMP_DIS | ZUPT_DIS
        )
        client = _FakeClient(capabilities=caps, responses=[resp, resp])

        applied = await set_imu_runtime_config(client, cfg)
        self.assertEqual(applied, cfg)
        cmd, resp_cmd, body, _ = client.requests[0]
        self.assertEqual(cmd, int(SensorCommand.SET_CONFIG))
        self.assertEqual(resp_cmd, int(SensorCommand.SET_CONFIG_RESP))
        self.assertEqual(len(body), 14)
        self.assertEqual(body[8], int(ImuAxisMode.LOW_POWER))
        self.assertEqual(body[9], int(ImuAxisMode.OFF))
        self.assertEqual(body[13], 0x01 | 0x04)

        queried = await get_imu_runtime_config(client)
        self.assertEqual(queried, cfg)
        self.assertEqual(client.requests[1][0], int(SensorCommand.GET_CONFIG))

    async def test_start_sensor_report_default_sends_no_config_command(self):
        start_body = struct.pack(">HHHH", 0, 100, 16, 2000)
        client = _FakeClient(
            capabilities=_caps(),
            responses=[Packet(command=int(SensorCommand.START_REPORT_RESP), body=start_body)],
        )
        info = await start_sensor_report(client)
        self.assertEqual(info.sample_rate_hz, 100)
        self.assertEqual(len(client.requests), 1)
        self.assertEqual(client.requests[0][0], int(SensorCommand.START_REPORT))

    async def test_start_sensor_report_with_accel_only_sends_config_then_start(self):
        caps = _caps(FeatureVersion(name="imu_calibration", major=1, minor=0))
        cfg_resp = _pack_config_resp(
            sample_rate_hz=25,
            accel_range_g=4,
            accel_mode=2,
            gyro_mode=0,
            watermark=16,
            flags=0,
        )
        start_resp = Packet(
            command=int(SensorCommand.START_REPORT_RESP),
            body=struct.pack(">HHHH", 0, 25, 4, 2000),
        )
        client = _FakeClient(capabilities=caps, responses=[cfg_resp, start_resp])
        info = await start_sensor_report(client, config=ImuRuntimeConfig.accel_only())
        self.assertEqual(info.sample_rate_hz, 25)
        self.assertEqual(info.accel_range_g, 4)
        self.assertEqual([req[0] for req in client.requests], [0x0608, 0x0601])

    async def test_legacy_firmware_raises_compatibility_error(self):
        legacy_client = _FakeClient(capabilities=_caps())
        with self.assertRaises(CompatibilityError):
            await start_sensor_report(legacy_client, config=ImuRuntimeConfig.accel_only())
        self.assertEqual(legacy_client.requests, [])

        # Also verify CMD_NOT_EXIST (6) fallback when capabilities were not preloaded.
        cmd_not_exist = Packet(command=int(SensorCommand.SET_CONFIG_RESP), body=struct.pack(">H", 6))
        unknown_client = _FakeClient(capabilities=None, responses=[cmd_not_exist])
        with self.assertRaises(CompatibilityError):
            await set_imu_runtime_config(unknown_client, ImuRuntimeConfig.accel_only())

    async def test_open_calibrated_imu_stream_passes_through_on_firmware_calibrated_device(self):
        caps = _caps(FeatureVersion(name="imu_calibration", major=1, minor=0))
        start_resp = Packet(
            command=int(SensorCommand.START_REPORT_RESP),
            body=struct.pack(">HHHH", 0, 100, 16, 2000),
        )
        stop_resp = Packet(
            command=int(SensorCommand.STOP_REPORT_RESP),
            body=struct.pack(">H", 0),
        )
        # Single-sample 0x0605 batch: seq=0 (u32), count=1 (u8), sample_size=16 (u8),
        # sample: timestamp_ms=100 (u32), ax=0, ay=0, az=2048 (1.0g @ ±16g), gx=0, gy=0, gz=0
        sample_body = struct.pack(">IBBIhhhhhh", 0, 1, 16, 100, 0, 0, 2048, 0, 0, 0)
        data_pkt = Packet(command=int(SensorCommand.DATA_FRAME), body=sample_body)

        client = _FakeClient(
            capabilities=caps,
            responses=[start_resp, stop_resp],
            data_packets=[data_pkt],
        )
        async with open_calibrated_imu_stream(client) as stream:
            self.assertIsNone(stream.profile)
            self.assertEqual(stream.calibration.accel_range_g, 16)
            batch = await stream.__anext__()
            self.assertEqual(len(batch.samples), 1)
            self.assertAlmostEqual(batch.samples[0].accel_g[2], 1.0, places=3)
            self.assertAlmostEqual(batch.samples[0].gyro_dps[0], 0.0, places=3)
        self.assertEqual([req[0] for req in client.requests], [0x0601, 0x0603])


if __name__ == "__main__":
    unittest.main()
