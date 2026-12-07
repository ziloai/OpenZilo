# SPDX-License-Identifier: MPL-2.0
"""Zero-dependency terminal styling, color policy and structured CLI layout helpers."""

from __future__ import annotations

import os
import re
import sys
import unicodedata
from typing import Iterable, Sequence, TextIO

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

_RESET = "\x1b[0m"
_CODES: dict[str, str] = {
    "bold": "1",
    "dim": "2",
    "italic": "3",
    "underline": "4",
    "red": "31",
    "green": "32",
    "yellow": "33",
    "blue": "34",
    "magenta": "35",
    "cyan": "36",
    "white": "37",
    "gray": "90",
    "bright_red": "91",
    "bright_green": "92",
    "bright_yellow": "93",
    "bright_blue": "94",
    "bright_magenta": "95",
    "bright_cyan": "96",
    "bg_red": "41",
    "bg_green": "42",
    "bg_yellow": "43",
    "bg_cyan": "46",
}

_COLOR_MODE = "auto"


def set_color_mode(mode: str) -> None:
    """Configure global CLI color mode: 'auto', 'always', or 'never'."""
    global _COLOR_MODE
    if mode not in ("auto", "always", "never"):
        raise ValueError(f"Unsupported color mode: {mode!r}")
    _COLOR_MODE = mode


def get_color_mode() -> str:
    return _COLOR_MODE


def use_color(stream: TextIO | None = None) -> bool:
    """Resolve whether ANSI color should be emitted for *stream* (clig.dev / no-color.org)."""
    if _COLOR_MODE == "always":
        return True
    if _COLOR_MODE == "never":
        return False
    if os.environ.get("NO_COLOR", "") != "":
        return False
    if os.environ.get("CLICOLOR") == "0":
        return False
    if os.environ.get("FORCE_COLOR", "") not in ("", "0"):
        return True
    if os.environ.get("CLICOLOR_FORCE", "") not in ("", "0"):
        return True
    if os.environ.get("TERM", "").lower() == "dumb":
        return False
    target = sys.stdout if stream is None else stream
    isatty = getattr(target, "isatty", None)
    return bool(isatty and isatty())


def _supports_unicode(stream: TextIO | None = None) -> bool:
    target = sys.stdout if stream is None else stream
    encoding = (getattr(target, "encoding", None) or "").lower()
    return "utf" in encoding


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def display_width(text: str) -> int:
    """Compute visible terminal column width ignoring ANSI escape sequences."""
    width = 0
    for ch in strip_ansi(text):
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def pad_cell(text: str, width: int, *, right: bool = False) -> str:
    pad = max(0, width - display_width(text))
    return (" " * pad + text) if right else (text + " " * pad)


def style(text: object, *tokens: str, stream: TextIO | None = None) -> str:
    raw = str(text)
    if not tokens or not use_color(stream):
        return raw
    codes = [_CODES[t] for t in tokens if t in _CODES]
    if not codes:
        return raw
    return f"\x1b[{';'.join(codes)}m{raw}{_RESET}"


def bold(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "bold", stream=stream)


def dim(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "dim", stream=stream)


def accent(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "bold", "bright_cyan", stream=stream)


def muted(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "gray", stream=stream)


def ok(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "bold", "bright_green", stream=stream)


def warn(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "bold", "bright_yellow", stream=stream)


def err(text: object, *, stream: TextIO | None = None) -> str:
    return style(text, "bold", "bright_red", stream=stream)


def badge(status: str, *, stream: TextIO | None = None) -> str:
    upper = status.upper()
    u = _supports_unicode(stream)
    if upper == "PASS":
        return ok("✓ PASS" if u else "[PASS]", stream=stream)
    if upper == "WARN":
        return warn("! WARN" if u else "[WARN]", stream=stream)
    if upper == "FAIL":
        return err("✗ FAIL" if u else "[FAIL]", stream=stream)
    if upper == "SKIP":
        return muted("- SKIP" if u else "[SKIP]", stream=stream)
    return style(("● " if u else "* ") + upper, "bright_cyan", stream=stream)


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if abs(value) < 1024.0 or unit == "GiB":
            return f"{int(value)} B" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024.0
    return f"{size} B"


def rssi_text(rssi: int, *, stream: TextIO | None = None) -> str:
    label = f"{rssi} dBm"
    if rssi >= -65:
        return ok(label, stream=stream)
    if rssi >= -80:
        return warn(label, stream=stream)
    return err(label, stream=stream)


def battery_text(percent: int, charging: bool = False, *, stream: TextIO | None = None) -> str:
    suffix = (" ⚡ charging" if _supports_unicode(stream) else " (charging)") if charging else ""
    label = f"{percent}%{suffix}"
    if percent >= 50:
        return ok(label, stream=stream)
    if percent >= 20:
        return warn(label, stream=stream)
    return err(label, stream=stream)


def banner(title: str, subtitle: str | None = None, *, stream: TextIO | None = None) -> str:
    u = _supports_unicode(stream)
    rule_char = "─" if u else "-"
    width = max(56, display_width(title) + 4, (display_width(subtitle) + 4) if subtitle else 0)
    top = muted(rule_char * width, stream=stream)
    lines = [top, accent(title, stream=stream)]
    if subtitle:
        lines.append(muted(subtitle, stream=stream))
    lines.append(top)
    return "\n".join(lines)


def section(title: str, *, stream: TextIO | None = None) -> str:
    u = _supports_unicode(stream)
    prefix = "▸ " if u else "> "
    return f"\n{style(prefix + title, 'bold', 'cyan', stream=stream)}"


def kv(label: str, value: object, *, key_width: int = 24, stream: TextIO | None = None) -> str:
    padded_key = pad_cell(f"{label}:", key_width)
    return f"{muted(padded_key, stream=stream)} {value}"


def table(
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
    *,
    right_align: Sequence[int] = (),
    stream: TextIO | None = None,
) -> str:
    row_list = [[str(cell) for cell in row] for row in rows]
    widths = [display_width(h) for h in headers]
    for row in row_list:
        for i, cell in enumerate(row):
            if i < len(widths):
                widths[i] = max(widths[i], display_width(cell))
    right_set = set(right_align)
    sep = "  "
    u = _supports_unicode(stream)
    header_line = sep.join(
        bold(pad_cell(h, widths[i], right=(i in right_set)), stream=stream)
        for i, h in enumerate(headers)
    )
    divider = muted(
        sep.join(("─" if u else "-") * w for w in widths),
        stream=stream,
    )
    body = [
        sep.join(
            pad_cell(row[i] if i < len(row) else "", widths[i], right=(i in right_set))
            for i in range(len(headers))
        )
        for row in row_list
    ]
    return "\n".join([header_line, divider, *body])


def error_line(message: object, *, stream: TextIO | None = None) -> str:
    target = sys.stderr if stream is None else stream
    return f"{err('Error:', stream=target)} {message}"


def warn_line(message: object, *, stream: TextIO | None = None) -> str:
    target = sys.stderr if stream is None else stream
    return f"{warn('Warning:', stream=target)} {message}"


def success_line(message: object, *, stream: TextIO | None = None) -> str:
    target = sys.stdout if stream is None else stream
    u = _supports_unicode(target)
    return f"{ok('✓' if u else '[OK]', stream=target)} {message}"


def info_line(message: object, *, stream: TextIO | None = None) -> str:
    target = sys.stderr if stream is None else stream
    u = _supports_unicode(target)
    return f"{style('●' if u else '*', 'bright_cyan', stream=target)} {message}"
