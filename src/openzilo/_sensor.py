# SPDX-License-Identifier: MPL-2.0
"""IMU reports and gesture/button events."""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
import struct

from ._errors import CompatibilityError, ProtocolError
from ._protocol import SensorCommand, ensure_success
from ._client import OpenZiloClient
from ._core import native, call

_IMU_RUNTIME_CONFIG_VERSION = 1
_IMU_RUNTIME_CONFIG_STRUCT = struct.Struct(">BBHHHBBBBBB")
_IMU_FLAG_TEMP_DIS = 1 << 0
_IMU_FLAG_HIRES_FIFO = 1 << 1
_IMU_FLAG_ZUPT_DIS = 1 << 2
_ERR_CMD_NOT_EXIST = 6


class ImuAxisMode(IntEnum):
    """Operating mode for an individual IMU sensor group (accel or gyro)."""

    OFF = 0
    LOW_POWER = 2
    LOW_NOISE = 3


@dataclass(frozen=True)
class ImuRuntimeConfig:
    """Volatile IMU runtime configuration (0x0606/0x0608).

    Settings apply until changed or device reboot. Set ``gyro_mode=ImuAxisMode.OFF``
    (or use :meth:`accel_only`) for 3-axis accelerometer-only streaming.
    """

    sample_rate_hz: int = 100
    accel_range_g: int = 16
    gyro_range_dps: int = 2000
    accel_mode: ImuAxisMode = ImuAxisMode.LOW_NOISE
    gyro_mode: ImuAxisMode = ImuAxisMode.LOW_NOISE
    accel_filter_bw: int = 6
    gyro_filter_bw: int = 6
    fifo_watermark: int = 32
    disable_temp: bool = False
    hires_fifo: bool = True
    auto_zero_bias: bool = True
    sensor_type: int = 2

    @classmethod
    def accel_only(
        cls,
        *,
        sample_rate_hz: int = 25,
        accel_range_g: int = 4,
        low_power: bool = True,
        fifo_watermark: int = 16,
    ) -> ImuRuntimeConfig:
        """Return a 3-axis accelerometer-only preset with the gyroscope off."""
        return cls(
            sample_rate_hz=sample_rate_hz,
            accel_range_g=accel_range_g,
            gyro_range_dps=2000,
            accel_mode=ImuAxisMode.LOW_POWER if low_power else ImuAxisMode.LOW_NOISE,
            gyro_mode=ImuAxisMode.OFF,
            accel_filter_bw=6,
            gyro_filter_bw=6,
            fifo_watermark=fifo_watermark,
            disable_temp=False,
            hires_fifo=False,
            auto_zero_bias=True,
        )


def _encode_imu_runtime_config(config: ImuRuntimeConfig) -> bytes:
    if not isinstance(config, ImuRuntimeConfig):
        raise TypeError("config must be ImuRuntimeConfig")
    accel_mode = ImuAxisMode(config.accel_mode)
    gyro_mode = ImuAxisMode(config.gyro_mode)
    flags = (
        (_IMU_FLAG_TEMP_DIS if config.disable_temp else 0)
        | (_IMU_FLAG_HIRES_FIFO if config.hires_fifo else 0)
        | (_IMU_FLAG_ZUPT_DIS if not config.auto_zero_bias else 0)
    )
    return _IMU_RUNTIME_CONFIG_STRUCT.pack(
        _IMU_RUNTIME_CONFIG_VERSION,
        int(config.sensor_type),
        int(config.sample_rate_hz),
        int(config.accel_range_g),
        int(config.gyro_range_dps),
        int(accel_mode),
        int(gyro_mode),
        int(config.accel_filter_bw),
        int(config.gyro_filter_bw),
        int(config.fifo_watermark),
        flags,
    )


def _parse_imu_runtime_config(body: bytes) -> ImuRuntimeConfig:
    if len(body) < 2:
        raise ProtocolError("IMU runtime config response is too short")
    error_code = struct.unpack_from(">H", body, 0)[0]
    if error_code == _ERR_CMD_NOT_EXIST:
        raise CompatibilityError("IMU runtime configuration is not supported by this firmware")
    ensure_success(error_code)
    payload = body[2:]
    if len(payload) != _IMU_RUNTIME_CONFIG_STRUCT.size:
        raise ProtocolError(
            f"Unexpected IMU runtime config payload length: {len(payload)}"
        )
    (
        version,
        sensor_type,
        sample_rate_hz,
        accel_range_g,
        gyro_range_dps,
        accel_mode,
        gyro_mode,
        accel_filter_bw,
        gyro_filter_bw,
        fifo_watermark,
        flags,
    ) = _IMU_RUNTIME_CONFIG_STRUCT.unpack(payload)
    if version != _IMU_RUNTIME_CONFIG_VERSION:
        raise ProtocolError(f"Unsupported IMU runtime config version: {version}")
    try:
        parsed_accel_mode = ImuAxisMode(accel_mode)
        parsed_gyro_mode = ImuAxisMode(gyro_mode)
    except ValueError as exc:
        raise ProtocolError(f"Unknown IMU axis mode in response: {exc}") from exc
    return ImuRuntimeConfig(
        sample_rate_hz=sample_rate_hz,
        accel_range_g=accel_range_g,
        gyro_range_dps=gyro_range_dps,
        accel_mode=parsed_accel_mode,
        gyro_mode=parsed_gyro_mode,
        accel_filter_bw=accel_filter_bw,
        gyro_filter_bw=gyro_filter_bw,
        fifo_watermark=fifo_watermark,
        disable_temp=bool(flags & _IMU_FLAG_TEMP_DIS),
        hires_fifo=bool(flags & _IMU_FLAG_HIRES_FIFO),
        auto_zero_bias=not bool(flags & _IMU_FLAG_ZUPT_DIS),
        sensor_type=sensor_type,
    )


def _check_imu_runtime_config_support(client: OpenZiloClient) -> None:
    caps = getattr(client, "capabilities", None)
    if caps is not None and not caps.supports("imu_calibration", major=1):
        raise CompatibilityError("IMU runtime configuration is not supported by this firmware")


async def get_imu_runtime_config(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> ImuRuntimeConfig:
    """Query the volatile IMU runtime configuration (0x0606)."""
    _check_imu_runtime_config_support(client)
    packet = await client.request(
        SensorCommand.GET_CONFIG,
        SensorCommand.GET_CONFIG_RESP,
        timeout_s=timeout_s,
    )
    return _parse_imu_runtime_config(bytes(packet.body))


async def set_imu_runtime_config(
    client: OpenZiloClient,
    config: ImuRuntimeConfig,
    *,
    timeout_s: float | None = None,
) -> ImuRuntimeConfig:
    """Apply volatile IMU runtime configuration (0x0608) and return the applied config."""
    _check_imu_runtime_config_support(client)
    body = _encode_imu_runtime_config(config)
    packet = await client.request(
        SensorCommand.SET_CONFIG,
        SensorCommand.SET_CONFIG_RESP,
        body,
        timeout_s=timeout_s,
    )
    return _parse_imu_runtime_config(bytes(packet.body))


class SensorGestureId(IntEnum):
    IDLE = 0
    ROTATE_BACK = 1
    ROTATE_FRONT = 2
    WAVE = 3


@dataclass(frozen=True)
class SensorStartInfo:
    sample_rate_hz: int
    accel_range_g: int
    gyro_range_dps: int


@dataclass(frozen=True)
class SensorStopInfo:
    pass


@dataclass(frozen=True)
class SensorDataSample:
    timestamp_ms: int
    accel_x: int
    accel_y: int
    accel_z: int
    gyro_x: int
    gyro_y: int
    gyro_z: int


@dataclass(frozen=True)
class SensorDataBatch:
    sequence_start: int
    frame_count: int
    sample_size: int
    samples: tuple[SensorDataSample, ...]


@dataclass(frozen=True)
class SensorDoubleTapEvent:
    timestamp_ms: int


@dataclass(frozen=True)
class SensorGestureEvent:
    timestamp_ms: int
    gesture_id: int


@dataclass(frozen=True)
class SensorKeyDoublePressEvent:
    timestamp_ms: int


@dataclass(frozen=True)
class SensorKeySinglePressEvent:
    timestamp_ms: int


async def start_sensor_report(
    client: OpenZiloClient,
    *,
    config: ImuRuntimeConfig | None = None,
    timeout_s: float | None = None,
) -> SensorStartInfo:
    """Start IMU reports. single-sample IMU firmware starts capture; gesture firmware requires
    gesture mode first. Both single-sample and batch reports are supported.

    When ``config`` is provided, applies the volatile IMU runtime configuration
    (e.g. :meth:`ImuRuntimeConfig.accel_only` for 3-axis accelerometer-only mode)
    before starting the stream. Leaving ``config=None`` preserves full compatibility
    with legacy firmware.
    """
    if config is not None:
        await set_imu_runtime_config(client, config, timeout_s=timeout_s)
    packet = await client.request(
        SensorCommand.START_REPORT,
        SensorCommand.START_REPORT_RESP,
        timeout_s=timeout_s,
    )
    return SensorStartInfo(**vars(call(native.parse_imu_config, bytes(packet.body))))


async def stop_sensor_report(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorStopInfo:
    """Stop reports; single-sample IMU firmware also stops capture, gesture firmware may retain it."""
    packet = await client.request(
        SensorCommand.STOP_REPORT,
        SensorCommand.STOP_REPORT_RESP,
        timeout_s=timeout_s,
    )
    call(native.parse_success, bytes(packet.body))
    return SensorStopInfo()


async def wait_sensor_data(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorDataBatch:
    """Wait for one 0x0605 batch after start_sensor_report() succeeds."""
    packet = await client.wait_for_command(SensorCommand.DATA_FRAME, timeout_s=timeout_s)
    return parse_sensor_data_batch(packet.body)


def parse_sensor_data_batch(body: bytes) -> SensorDataBatch:
    batch = call(native.parse_imu, bytes(body))
    return SensorDataBatch(
        sequence_start=batch.sequence_start, frame_count=batch.frame_count,
        sample_size=batch.sample_size,
        samples=tuple(SensorDataSample(**vars(sample)) for sample in batch.samples),
    )


def parse_sensor_double_tap_event(body: bytes) -> SensorDoubleTapEvent:
    return SensorDoubleTapEvent(timestamp_ms=call(native.parse_device_event, 0x0701, bytes(body)).timestamp)


def parse_sensor_gesture_event(body: bytes) -> SensorGestureEvent:
    event = call(native.parse_device_event, 0x0702, bytes(body))
    return SensorGestureEvent(timestamp_ms=event.timestamp, gesture_id=event.gesture_id)


def sensor_gesture_name(gesture_id: int | SensorGestureId) -> str:
    value = int(gesture_id)
    return native.sensor_gesture_name(value) if 0 <= value <= 255 else f"unknown({value})"


def parse_sensor_key_double_press_event(body: bytes) -> SensorKeyDoublePressEvent:
    return SensorKeyDoublePressEvent(timestamp_ms=call(native.parse_device_event, 0x0703, bytes(body)).timestamp)


def parse_sensor_key_single_press_event(body: bytes) -> SensorKeySinglePressEvent:
    return SensorKeySinglePressEvent(timestamp_ms=call(native.parse_device_event, 0x0704, bytes(body)).timestamp)


async def wait_sensor_double_tap_event(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorDoubleTapEvent:
    packet = await client.wait_for_command(SensorCommand.DOUBLE_TAP, timeout_s=timeout_s)
    return parse_sensor_double_tap_event(packet.body)


async def wait_sensor_gesture_event(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorGestureEvent:
    packet = await client.wait_for_command(SensorCommand.GESTURE, timeout_s=timeout_s)
    return parse_sensor_gesture_event(packet.body)


async def wait_sensor_key_double_press_event(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorKeyDoublePressEvent:
    packet = await client.wait_for_command(
        SensorCommand.KEY_DOUBLE_PRESS,
        timeout_s=timeout_s,
    )
    return parse_sensor_key_double_press_event(packet.body)


async def wait_sensor_key_single_press_event(
    client: OpenZiloClient,
    *,
    timeout_s: float | None = None,
) -> SensorKeySinglePressEvent:
    packet = await client.wait_for_command(
        SensorCommand.KEY_SINGLE_PRESS,
        timeout_s=timeout_s,
    )
    return parse_sensor_key_single_press_event(packet.body)
