# Changelog

## 0.8.0 - 2026-12-07

### Live audio batching, unlimited duration, and encoder configuration

- Support live audio v2 batching negotiation (`0x0520`) via optional `batch_frames` (1–4) with automatic fallback to legacy v1 framing on older firmware.
- Change the default `recording_timeout_s` in `open_live_audio_stream()` and `receive_live_audio_file()` to `None` (unlimited recording duration) while keeping explicit finite timeouts supported.
- Add optional `AudioEncoderConfig` (`0x051C`/`0x051E`) and recording presets for configurable voice DTX and encoder settings on supported firmware.

### IMU runtime configuration and firmware calibration passthrough

- Add optional `ImuRuntimeConfig` for 3-axis low-power and custom IMU streaming modes.
- Detect firmware-advertised `imu_calibration` capability in `open_calibrated_imu_stream()` to pass through device-calibrated samples without host double-calibration (`applied_components=()`).

### Built-in official OTA verification key and core dependency

- Bump minimum `libopenzilo` dependency to `>=0.2.3`.
- Default `trusted_public_key=None` in `inspect_firmware_bundle()` and `update_firmware()` to verify signed firmware bundles automatically against the built-in official P-256 public key while preserving explicit PEM overrides.

### CLI, Connect host, and examples

- Add styled terminal UI formatting to the CLI and interactive shell, and harden `ConnectHost` subscription event queues and live-stream validator locking.
- Modernize existing examples and add examples for 3-axis low-power IMU, voice DTX recording, device events, and device logs.

## 0.7.0 - 2026-12-01

### Shared native core and codecs

- Delegate protocol v4 framing, session and capability rules, recording/download/live-audio state machines, IMU calibration and signed OTA bundle verification to `libopenzilo>=0.2.0`, sharing portable semantics with the Android SDK.
- Decode mono/stereo Opus (OP2C) and legacy Speex natively in Rust to PCM and WAV without `ffmpeg` or PyAV, and remove the runtime `cryptography` dependency (`openzilo[pcm]` and CLI `--ffmpeg` remain accepted for compatibility).

### Local Connect API v2 host and client

- Add `ConnectHost`, `ConnectClient`, Connect API v2 event/status/posture types and the `openzilo host` CLI command to share one BLE ring connection across local clients over NDJSON (TCP, Unix domain socket or stdio).
- Support `status`, `imu`, `gesture`, `live`, `audio`, `recording` and `time` topics with scoped authorization, optional shared token checks, reference-counted IMU leases and automatic exclusive-control cleanup on client disconnect.

### Python 3.11+ requirement and documentation

- Require Python 3.11 or later (`requires-python = ">=3.11"`) and test Python 3.11–3.14 in CI. Python 3.10 environments remain resolved to `0.6.4` by `pip` and `uv`.
- Add generated CLI reference pages, federated documentation manifest metadata, and community/application links.

## 0.6.4 - 2026-11-24

- Recover from a packet body CRC failure by dropping the corrupt packet and continuing to process valid packets from the same BLE receive batch.
- Use acknowledged GATT writes for macOS firmware updates and split OTA frames into chunks that fit the negotiated ATT MTU.
- Document how to install releases from PyPI and development builds from Git, and update the OpenZilo-Gesture links.

## 0.6.3 - 2026-11-11

### Connection signal strength

- Add `get_connection_rssi()` and `openzilo rssi` to query connection signal strength in dBm on supported firmware.
- Check the device capability before querying; serialize RSSI requests and require reconnection after an ambiguous timeout, cancellation or malformed response.

### Unlimited recording

- Accept `AudioRecordingConfig(max_duration_ms=0)` for unlimited recording on firmware `V2.001.0002.0002` or later.
- Keep the SDK default recording limit at 60000 ms. Finite limits remain 20–60000 ms in 20 ms increments.

### Documentation

- Synchronize Chinese and English feature requirements, examples and compatibility guidance.
- Keep public documentation focused on supported APIs, protocol contracts and observable behavior.


## 0.6.2 - 2026-10-22

### Signed firmware bundles

- Add `inspect_firmware_bundle()` and `ota-inspect` for offline signature verification and complete metadata display, including JSON output.
- Verify the manifest signature, signing key ID, payload digest, length and encrypted APP header before an update starts.
- Check device model, board and allowed starting versions before transmitting only the inner OTA payload. Reconnect and verify the full running version after reboot.
- Require explicit opt-in for test-profile bundles. Verification requires an independently trusted P-256 public key; a downloaded bundle cannot supply its own trust anchor.

### Local IMU calibration

- Add six-face accelerometer fitting, stationary gyroscope bias fitting and independent validation.
- Store validated profiles locally, bound to the device identifier, model, exact firmware version and sensor ranges.
- Add `imu-calibrate` and explicit calibrated streams in g and deg/s. Preserve raw streaming and avoid applying corrections twice.
- Perform all calibration on the host without writing calibration parameters to the ring. A new firmware image is not required for supported IMU contracts.

### Breaking change and migration

`update_firmware()` and `ota-update` now accept only signed OTA ZIPs. Raw BIN input and the `version`, `sha256` and `expected_model` overrides have been removed. Version and compatibility fields come from verified metadata.

```python
from pathlib import Path
import openzilo as sdk

# ring is an already connected OpenZiloClient.
bundle = Path("firmware.ota.zip").read_bytes()
public_key = Path("trusted-signing-public.pem").read_bytes()
metadata = sdk.inspect_firmware_bundle(bundle, trusted_public_key=public_key)
info = await sdk.update_firmware(ring, bundle, trusted_public_key=public_key)
```

`cryptography>=43` is now a required dependency. Existing firmware OTA wire protocols remain unchanged. Device-side encryption-key matching and rollback enforcement remain device checks; host verification does not confirm installation or hardware calibration accuracy.
