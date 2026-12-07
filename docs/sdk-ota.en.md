# Update firmware with the SDK

--8<-- "docs/_includes/devices.en.md"

Transfer an official application firmware package through Python and verify the version after reboot. Discover features first; see the [firmware guide](../wiki/Firmware-Updates.md) for downloads and device instructions.

Code snippets use `import openzilo as sdk`; `ring` is a connected client. See the [quick start](sdk-quickstart.en.md) for a complete connection example.

## Firmware updates

On macOS, the SDK's built-in BLE transport sends OTA data frames using GATT writes with response. The NUS RX characteristic must support this write mode. Each write uses the current ATT MTU minus three bytes, up to 244 bytes. If the MTU is unavailable or invalid, each write uses up to 20 bytes.

--8<-- "docs/_includes/features.en.md:ota"

`update_firmware()` and `ota-update` update application firmware; inspect the installed command with `openzilo ota-update --help`. They do not update the bootloader. Use an official package listing your model and starting version. Back up recordings, stop recording, downloads and IMU reporting, and maintain power and connection. The update exclusively owns this connection until it finishes.

Use the signed OTA ZIP supplied in the release instructions; examples call it `firmware.ota.zip`. `libopenzilo` embeds the official production signing public key and verifies signatures automatically by default; pass `trusted_public_key` or `--public-key` only when overriding with a custom or test key.

```python
from pathlib import Path

bundle = Path("firmware.ota.zip").read_bytes()
metadata = sdk.inspect_firmware_bundle(bundle)
print(metadata.version, metadata.model, metadata.board)
async with sdk.OpenZiloClient(address=ADDRESS) as ring:
    info = await sdk.update_firmware(ring, bundle)
```

Display all verified metadata offline, without connecting to a ring:

```bash
openzilo ota-inspect firmware.ota.zip
# Add --json for machine-readable output, or --public-key trusted-signing-public.pem to override the built-in key.
```

`inspect_firmware_bundle()` returns a `FirmwareBundle` whose `manifest` property is a fresh dictionary of all verified fields. Invalid signatures fail without a success marker. Successful inspection establishes package authenticity and integrity; device compatibility is checked before uploading.

```bash
openzilo ota-update --address ADDRESS firmware.ota.zip
```

Offline checks establish package authenticity and integrity. Before upload, the SDK checks model, hardware compatibility and source version; unknown compatibility information is rejected. An empty `source_versions` allows any starting version. Test bundles require `allow_test_firmware=True` or `--allow-test-firmware`. Device security policy may still reject installation; offline verification does not confirm installation.

OTA accepts only this signed ZIP format and rejects raw BIN input. The target version and compatibility fields come from verified metadata; `version`, `sha256`, and `expected_model` overrides have been removed. The full runtime version, using the full string reported by the device, is compared after reboot. Updating to the already running version is rejected. See [update_firmware.py](../examples/update_firmware.py) for a runnable example.

| Argument | Meaning |
| --- | --- |
| `client` / `firmware` | Connected client and the complete package bytes. |
| `trusted_public_key=None` | Optional PEM P-256 public key bytes override; defaults to the official production key embedded in `libopenzilo`. |
| `allow_test_firmware=False` | Explicitly permit test ZIPs. |
| `progress=None` | Synchronous `(sent, total)` callback in bytes, for transfer progress only. Device resume requests may skip an already received prefix. |
| `timeout_s=30.0` | Timeout for a single check, transfer or reconnection operation. |
| `total_timeout_s=600.0` | Total limit for preparation checks and transfer. |
| `reboot_timeout_s=90.0` | Limit for reboot, reconnect and version verification after transfer confirmation. |

Returns `SystemInfo` read after reboot and reconnection. The SDK returns successfully only after verifying device identity and the target version. **100% transfer or a BLE disconnect does not mean installation succeeded.** Device rejection raises `DeviceError`; timeouts, transport failure and invalid responses raise `TimeoutError`, `TransportError` and `ProtocolError`. Cancellation does not withdraw received bytes; reconnect and read the version after failure.

See the [firmware update guide](../wiki/Firmware-Updates.md) for releases and recovery.
