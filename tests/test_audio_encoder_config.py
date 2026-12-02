# SPDX-License-Identifier: MPL-2.0
import asyncio
import struct
import unittest

import openzilo
from openzilo import (
    AudioEncoderConfig,
    AudioOutput,
    AudioRecordingConfig,
    AudioSignalHint,
    CompatibilityError,
    DeviceCapabilities,
    FeatureVersion,
    Packet,
    get_audio_encoder_config,
    set_audio_encoder_config,
    start_audio_recording,
)
from openzilo._protocol import AudioCommand


class _FakeClient:
    def __init__(self, *, capabilities=None, responses=None):
        self.capabilities = capabilities
        self.responses = list(responses or [])
        self.requests = []
        self._recording_control_lock = asyncio.Lock()
        self._recording_active = False

    def _check_command_access(self, _command):
        return None

    async def request(self, command, response_command, body=b"", *, timeout_s=None):
        self.requests.append((int(command), int(response_command), bytes(body), timeout_s))
        if not self.responses:
            raise AssertionError(f"Unexpected request: 0x{int(command):04X}")
        return self.responses.pop(0)


def _caps(*features):
    return DeviceCapabilities(
        source="device",
        firmware_version="V2.001.0002.0003",
        model="Open Zilo",
        features=tuple(features),
    )


def _pack_encoder_resp(
    *,
    error_code=0,
    version=1,
    complexity=1,
    vbr=1,
    constrained_vbr=1,
    dtx=0,
    fec=0,
    loss=0,
    signal=3001,
):
    body = struct.pack(
        ">HBBBBBBBH",
        error_code,
        version,
        complexity,
        vbr,
        constrained_vbr,
        dtx,
        fec,
        loss,
        signal,
    )
    return Packet(command=int(AudioCommand.ENCODER_CONFIG_SET), body=body)


def _pack_recording_config_resp(cfg: AudioRecordingConfig):
    # Matches firmware 0x0513/0x0515 34-byte response layout (2B err + 32B settings)
    raw = bytearray(34)
    struct.pack_into(">H", raw, 0, 0)
    raw[2] = 1
    raw[3] = int(cfg.output)
    raw[4] = int(cfg.disconnect_policy)
    raw[5] = cfg.channels
    struct.pack_into(">I", raw, 6, cfg.bitrate)
    struct.pack_into(">HHH", raw, 10, cfg.gain_left_q8, cfg.gain_right_q8, cfg.max_duration_ms)
    struct.pack_into(">H", raw, 16, 16000)
    struct.pack_into(">H", raw, 18, 20)
    raw[20] = 3
    raw[21] = 1
    raw[22] = 1
    raw[23] = 1
    raw[24] = 0
    raw[25] = 0
    raw[26] = 0
    struct.pack_into(">H", raw, 27, 3001)
    raw[29] = 16
    struct.pack_into(">HH", raw, 30, 100, 2048)
    return Packet(command=int(AudioCommand.RECORDING_CONFIG_SET), body=bytes(raw))


class AudioEncoderConfigTests(unittest.IsolatedAsyncioTestCase):
    def test_public_exports_and_presets(self):
        for name in (
            "AudioEncoderConfig",
            "AudioSignalHint",
            "get_audio_encoder_config",
            "set_audio_encoder_config",
        ):
            self.assertIn(name, openzilo.__all__)
            self.assertTrue(hasattr(openzilo, name))

        mono = AudioRecordingConfig.mono_voice(output=AudioOutput.LIVE)
        self.assertEqual(mono.channels, 1)
        self.assertEqual(mono.bitrate, 16000)
        self.assertEqual(mono.output, AudioOutput.LIVE)

        stereo = AudioRecordingConfig.stereo()
        self.assertEqual(stereo.channels, 2)
        self.assertEqual(stereo.bitrate, 32000)

        dtx = AudioEncoderConfig.voice_dtx()
        self.assertTrue(dtx.dtx)
        self.assertEqual(dtx.complexity, 1)
        self.assertEqual(dtx.signal, AudioSignalHint.VOICE)

    async def test_get_and_set_encoder_config_roundtrip(self):
        caps = _caps(FeatureVersion(name="imu_calibration", major=1, minor=0))
        enc = AudioEncoderConfig.voice_dtx()
        resp = _pack_encoder_resp(complexity=1, vbr=1, constrained_vbr=1, dtx=1, signal=3001)
        client = _FakeClient(capabilities=caps, responses=[resp, resp])

        applied = await set_audio_encoder_config(client, enc)
        self.assertEqual(applied, enc)
        cmd, resp_cmd, body, _ = client.requests[0]
        self.assertEqual(cmd, int(AudioCommand.SET_ENCODER_CONFIG))
        self.assertEqual(resp_cmd, int(AudioCommand.ENCODER_CONFIG_SET))
        self.assertEqual(len(body), 9)
        self.assertEqual(body[4], 1)  # dtx=1

        queried = await get_audio_encoder_config(client)
        self.assertEqual(queried, enc)
        self.assertEqual(client.requests[1][0], int(AudioCommand.GET_ENCODER_CONFIG))

    async def test_start_audio_recording_legacy_zero_args_unchanged(self):
        start_resp = Packet(command=int(AudioCommand.RECORDING_STARTED), body=struct.pack(">HI", 0, 42))
        client = _FakeClient(capabilities=_caps(), responses=[start_resp])
        sid = await start_audio_recording(client)
        self.assertEqual(sid, 42)
        self.assertEqual([req[0] for req in client.requests], [int(AudioCommand.START_RECORDING)])

    async def test_start_audio_recording_with_optional_configs(self):
        caps = _caps(FeatureVersion(name="imu_calibration", major=1, minor=0))
        rec_cfg = AudioRecordingConfig.mono_voice(output=AudioOutput.LIVE)
        enc_cfg = AudioEncoderConfig.voice_dtx()
        client = _FakeClient(
            capabilities=caps,
            responses=[
                _pack_recording_config_resp(rec_cfg),
                _pack_encoder_resp(dtx=1),
                Packet(command=int(AudioCommand.RECORDING_STARTED), body=struct.pack(">HI", 0, 7)),
            ],
        )
        sid = await start_audio_recording(client, config=rec_cfg, encoder_config=enc_cfg)
        self.assertEqual(sid, 7)
        self.assertEqual(
            [req[0] for req in client.requests],
            [
                int(AudioCommand.SET_RECORDING_CONFIG),
                int(AudioCommand.SET_ENCODER_CONFIG),
                int(AudioCommand.START_RECORDING),
            ],
        )

    async def test_legacy_firmware_rejects_encoder_config(self):
        legacy_client = _FakeClient(capabilities=_caps())
        with self.assertRaises(CompatibilityError):
            await set_audio_encoder_config(legacy_client, AudioEncoderConfig.voice_dtx())
        self.assertEqual(legacy_client.requests, [])

        cmd_not_exist = Packet(command=int(AudioCommand.ENCODER_CONFIG_SET), body=struct.pack(">H", 6))
        unknown_client = _FakeClient(capabilities=None, responses=[cmd_not_exist])
        with self.assertRaises(CompatibilityError):
            await set_audio_encoder_config(unknown_client, AudioEncoderConfig.voice_dtx())


if __name__ == "__main__":
    unittest.main()
