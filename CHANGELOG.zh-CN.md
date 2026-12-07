<a id="changelog"></a>

# 更新日志

## 0.8.0 - 2026-12-07

<a id="live-audio-batching-unlimited-duration-and-encoder-configuration"></a>

### 实时音频合包、不限时长录音与编码器配置

- 支持实时音频 v2 合包协商（`0x0520`），可通过可选参数 `batch_frames`（1–4）配置合包帧数，并在旧版固件上自动回退到 v1 协议。
- 将 `open_live_audio_stream()` 与 `receive_live_audio_file()` 的 `recording_timeout_s` 默认值改为 `None`（不限录音时长），同时保留显式有限超时设置。
- 新增可选 `AudioEncoderConfig`（`0x051C`/`0x051E`）及录音预设，在支持的固件上可配置语音 DTX 与编码器参数。

<a id="imu-runtime-configuration-and-firmware-calibration-passthrough"></a>

### IMU 运行时配置与固件校准透传

- 新增可选 `ImuRuntimeConfig`，支持 3 轴低功耗及自定义 IMU 采样模式。
- `open_calibrated_imu_stream()` 自动检测固件声明的 `imu_calibration` 能力，在已启用固件校准的设备上直接透传设备校准数据，避免本机二次校准（`applied_components=()`）。

<a id="built-in-official-ota-verification-key-and-core-dependency"></a>

### 内置官方 OTA 验签公钥与核心依赖升级

- 将最低 `libopenzilo` 依赖版本升级至 `>=0.2.3`。
- `inspect_firmware_bundle()` 与 `update_firmware()` 的 `trusted_public_key` 默认为 `None`，自动使用内置官方 P-256 公钥验签官方固件包，并继续支持显式传入 PEM 公钥覆盖。

<a id="cli-connect-host-and-examples"></a>

### CLI、Connect 宿主与示例

- 为 CLI 与交互式 Shell 新增终端配色和排版输出，并加固 `ConnectHost` 的订阅事件队列与实时音频校验器锁机制。
- 更新现有示例，新增 3 轴低功耗 IMU、语音 DTX 录音、设备事件与设备日志示例。

## 0.7.0 - 2026-12-01

<a id="shared-native-core-and-codecs"></a>

### 共享原生核心与音频编解码

- 将协议 v4 分帧、会话与能力检查、录音／下载／实时音频状态机、本机 IMU 校准及签名 OTA 包验签委托给 `libopenzilo>=0.2.0`，与 Android SDK 共用一致的跨平台语义。
- 由原生 Rust 直接将单声道／双声道 Opus（OP2C）与旧版 Speex 解码为 PCM 和 WAV，无需安装 `ffmpeg` 或 PyAV，并移除运行时的 `cryptography` 依赖（保留 `openzilo[pcm]` 与 CLI `--ffmpeg` 以兼容现有脚本）。

<a id="local-connect-api-v2-host-and-client"></a>

### 本机 Connect API v2 宿主与客户端

- 新增 `ConnectHost`、`ConnectClient`、Connect API v2 状态／姿态／手势事件类型及 `openzilo host` 子命令，通过 NDJSON（TCP、Unix 域套接字或 stdio）向本机多个客户端共享单条蓝牙连接。
- 支持 `status`、`imu`、`gesture`、`live`、`audio`、`recording`、`time` 主题，提供按权限范围授权、可选令牌校验、IMU 引用计数租约及客户端断开时的独占资源自动回收。

<a id="python-311-requirement-and-documentation"></a>

### Python 3.11+ 运行环境与文档

- 最低运行环境提升至 Python 3.11（`requires-python = ">=3.11"`），CI 覆盖 Python 3.11–3.14；Python 3.10 环境由 `pip` 和 `uv` 自动保留在 `0.6.4`。
- 新增自动生成的 CLI 参数参考、联邦文档清单以及社区与新应用链接。

## 0.6.4 - 2026-11-24

- BLE 数据包的包体 CRC 校验失败时，仅丢弃损坏的包，继续处理同一批接收数据中的有效包。
- macOS 固件升级使用带响应的 GATT 写入，并根据协商的 ATT MTU 对 OTA 数据分包。
- 更新 PyPI 正式版和 Git 开发版安装说明，以及 OpenZilo-Gesture 链接。

## 0.6.3 - 2026-11-11

<a id="connection-signal-strength"></a>

### 连接信号强度

- 新增 `get_connection_rssi()` 和 `openzilo rssi`，在受支持的固件上查询当前连接信号强度，单位为 dBm。
- 查询前检查设备能力，串行处理 RSSI 请求；超时、取消或响应格式异常导致结果不明确时，要求重新连接后再查询。

<a id="unlimited-recording"></a>

### 不限时录音

- 支持 `AudioRecordingConfig(max_duration_ms=0)`，在固件 `V2.001.0002.0002` 及以上版本启用不限时录音。
- SDK 默认录音上限仍为 60000 毫秒；有限时长仍为 20–60000 毫秒，须为 20 的整数倍。

<a id="documentation"></a>

### 文档

- 同步中英文功能要求、示例与适配说明。
- 公开文档聚焦受支持的接口、协议约定及可观察行为。


## 0.6.2 - 2026-10-22

<a id="signed-firmware-bundles"></a>

### 签名固件包

- 新增 `inspect_firmware_bundle()` 和 `ota-inspect`，支持离线验签和完整元数据展示，包括 JSON 输出。
- 升级开始前验证清单签名、签名密钥标识、内部数据摘要、长度和加密应用固件头。
- 发送内部 OTA 数据前核对设备型号、板型和允许的起始版本；重启后重新连接，核对完整运行版本。
- 测试配置包需显式允许。验签公钥必须通过独立可信渠道取得，不能直接信任下载包附带的公钥。

<a id="local-imu-calibration"></a>

### 本机 IMU 校准

- 新增加速度计六面拟合、陀螺仪静止零偏拟合和独立验证。
- 已验证的配置保存在本机，并绑定设备标识、型号、完整固件版本和传感器量程。
- 新增 `imu-calibrate` 和显式校正数据流，以 g 和度/秒输出，保留原始数据流并避免重复校正。
- 校准全部在电脑端完成，不向戒指写入校准参数；受支持的 IMU 功能契约无需为此升级固件。

<a id="breaking-change-and-migration"></a>

### 不兼容改动与迁移

`update_firmware()` 和 `ota-update` 现在只接受签名 OTA ZIP。原始 BIN 输入及 `version`、`sha256`、`expected_model` 覆盖参数已移除，版本和适配信息改为从已验签的元数据中读取。

```python
from pathlib import Path
import openzilo as sdk

# ring 表示已经连接的 OpenZiloClient。
bundle = Path("firmware.ota.zip").read_bytes()
public_key = Path("trusted-signing-public.pem").read_bytes()
metadata = sdk.inspect_firmware_bundle(bundle, trusted_public_key=public_key)
info = await sdk.update_firmware(ring, bundle, trusted_public_key=public_key)
```

新增必需依赖 `cryptography>=43`。现有固件 OTA 传输协议保持不变。设备侧加密密钥匹配和防回滚仍由设备检查；电脑端验签不代表已安装成功，也不能证明实机校准精度。
