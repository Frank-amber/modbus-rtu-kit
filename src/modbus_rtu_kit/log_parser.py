"""Serial hex-capture log parser and request/response dissector for Modbus RTU."""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional

from modbus_rtu_kit.codec import dissect_rtu_frame
from modbus_rtu_kit.register_map import RegisterDef, decode_register_map

_DIR_RE = re.compile(r"\b(TX|RX|REQ|RESP|SEND|RECV)\b", re.IGNORECASE)
_HEX_TOKEN_RE = re.compile(r"(?:0x)?([0-9A-Fa-f]{2})\b")


def extract_hex_bytes(line: str) -> bytes:
    """Extract hex byte tokens from a serial sniffer log line."""
    # Strip leading timestamps like [12:34:56.789] or 2026-12-14 08:00:00
    cleaned = re.sub(r"^\s*\[?[\d:\-./ T]+\]?\s*", "", line)
    # Strip direction labels
    cleaned = re.sub(r"\b(?:TX|RX|REQ|RESP|SEND|RECV)\b\s*[:=\->]?\s*", "", cleaned, flags=re.IGNORECASE)
    # Handle contiguous hex string (e.g. 01030000000AC5CD)
    compact = cleaned.strip().replace(":", "").replace("-", "").replace(" ", "")
    if len(compact) >= 8 and len(compact) % 2 == 0 and re.fullmatch(r"[0-9A-Fa-f]+", compact):
        return bytes.fromhex(compact)
    tokens = _HEX_TOKEN_RE.findall(cleaned)
    return bytes(int(tok, 16) for tok in tokens)


def parse_bus_log(
    lines: Iterable[str],
    register_defs: Optional[List[RegisterDef]] = None,
) -> Dict[str, object]:
    """Parse a multi-line RS-485 hex capture log and pair requests with responses."""
    frames: List[Dict[str, object]] = []
    last_req_start: Optional[int] = None
    last_req_slave: Optional[int] = None
    valid_count = 0
    invalid_count = 0

    for line_no, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        dir_match = _DIR_RE.search(stripped)
        direction: Optional[str] = None
        if dir_match:
            tok = dir_match.group(1).upper()
            direction = "TX" if tok in ("TX", "REQ", "SEND") else "RX"

        raw_bytes = extract_hex_bytes(stripped)
        if len(raw_bytes) < 4:
            continue

        entry = dissect_rtu_frame(raw_bytes, direction=direction)
        entry["line"] = line_no
        if entry.get("valid_crc"):
            valid_count += 1
        else:
            invalid_count += 1

        if entry.get("frame_type") == "request" and "start_address" in entry:
            last_req_start = int(str(entry["start_address"]), 16)
            last_req_slave = int(entry["slave_id"])
        elif (
            entry.get("frame_type") == "response"
            and "registers" in entry
            and register_defs
            and last_req_start is not None
            and entry.get("slave_id") == last_req_slave
        ):
            regs: List[int] = entry["registers"]  # type: ignore[assignment]
            store = {last_req_start + i: w for i, w in enumerate(regs)}
            matching = [
                r for r in register_defs
                if last_req_start <= r.address and (r.address + r.word_count) <= (last_req_start + len(regs))
            ]
            if matching:
                entry["decoded"] = decode_register_map(matching, store)

        frames.append(entry)

    return {
        "total_frames": len(frames),
        "valid_crc_frames": valid_count,
        "invalid_crc_frames": invalid_count,
        "frames": frames,
    }
