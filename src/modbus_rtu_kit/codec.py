"""Modbus RTU frame encoding, decoding, CRC-16 verification, and frame dissection."""

from __future__ import annotations

import struct
from typing import Dict, List, Optional, Sequence, Tuple


class ModbusError(ValueError):
    """Raised when a Modbus frame is malformed or fails checksum verification."""


FUNCTION_NAMES: Dict[int, str] = {
    0x01: "Read Coils",
    0x02: "Read Discrete Inputs",
    0x03: "Read Holding Registers",
    0x04: "Read Input Registers",
    0x05: "Write Single Coil",
    0x06: "Write Single Register",
    0x0F: "Write Multiple Coils",
    0x10: "Write Multiple Registers",
}

EXCEPTION_NAMES: Dict[int, str] = {
    0x01: "Illegal Function",
    0x02: "Illegal Data Address",
    0x03: "Illegal Data Value",
    0x04: "Server Device Failure",
    0x05: "Acknowledge",
    0x06: "Server Device Busy",
    0x08: "Memory Parity Error",
    0x0A: "Gateway Path Unavailable",
    0x0B: "Gateway Target Device Failed to Respond",
}


def crc16_modbus(data: bytes | bytearray) -> int:
    """Compute standard CRC-16/MODBUS (poly 0xA001, init 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def append_crc(pdu_with_addr: bytes) -> bytes:
    """Append little-endian CRC-16/MODBUS to an address+PDU payload."""
    return pdu_with_addr + struct.pack("<H", crc16_modbus(pdu_with_addr))


def verify_frame(frame: bytes) -> bool:
    """Verify that a raw Modbus RTU frame has valid length and CRC-16."""
    if len(frame) < 4:
        return False
    return crc16_modbus(frame[:-2]) == struct.unpack("<H", frame[-2:])[0]


def _check_slave(slave_id: int) -> None:
    if not (0 <= slave_id <= 247):
        raise ModbusError(f"slave_id must be in 0..247, got {slave_id}")


def build_read_bits(
    slave_id: int,
    start_addr: int,
    count: int,
    function_code: int = 0x01,
) -> bytes:
    """Build a Read Coils (0x01) or Read Discrete Inputs (0x02) RTU frame."""
    if slave_id == 0:
        raise ModbusError("Broadcast slave_id=0 is not allowed for read commands")
    _check_slave(slave_id)
    if function_code not in (0x01, 0x02):
        raise ModbusError(f"Unsupported bit-read function code: 0x{function_code:02X}")
    if not (0 <= start_addr <= 0xFFFF):
        raise ModbusError(f"start_addr out of range: {start_addr}")
    if not (1 <= count <= 2000):
        raise ModbusError(f"count must be in 1..2000, got {count}")
    return append_crc(struct.pack(">BBHH", slave_id, function_code, start_addr, count))


def build_read_registers(
    slave_id: int,
    start_addr: int,
    count: int,
    function_code: int = 0x03,
) -> bytes:
    """Build a Read Holding (0x03) or Read Input (0x04) Registers RTU frame."""
    if slave_id == 0:
        raise ModbusError("Broadcast slave_id=0 is not allowed for read commands")
    _check_slave(slave_id)
    if function_code not in (0x03, 0x04):
        raise ModbusError(f"Unsupported read function code: 0x{function_code:02X}")
    if not (0 <= start_addr <= 0xFFFF):
        raise ModbusError(f"start_addr out of range: {start_addr}")
    if not (1 <= count <= 125):
        raise ModbusError(f"count must be in 1..125, got {count}")
    return append_crc(struct.pack(">BBHH", slave_id, function_code, start_addr, count))


def build_write_single_coil(slave_id: int, addr: int, state: bool) -> bytes:
    """Build a Write Single Coil (0x05) RTU frame."""
    _check_slave(slave_id)
    if not (0 <= addr <= 0xFFFF):
        raise ModbusError(f"addr out of range: {addr}")
    raw_val = 0xFF00 if state else 0x0000
    return append_crc(struct.pack(">BBHH", slave_id, 0x05, addr, raw_val))


def build_write_single_register(slave_id: int, addr: int, value: int) -> bytes:
    """Build a Write Single Register (0x06) RTU frame."""
    _check_slave(slave_id)
    if not (0 <= addr <= 0xFFFF):
        raise ModbusError(f"addr out of range: {addr}")
    if not (0 <= value <= 0xFFFF):
        raise ModbusError(f"value must be uint16, got {value}")
    return append_crc(struct.pack(">BBHH", slave_id, 0x06, addr, value))


def build_write_multiple_coils(
    slave_id: int,
    start_addr: int,
    states: Sequence[bool],
) -> bytes:
    """Build a Write Multiple Coils (0x0F) RTU frame."""
    _check_slave(slave_id)
    if not states or len(states) > 1968:
        raise ModbusError(f"states length must be 1..1968, got {len(states)}")
    byte_count = (len(states) + 7) // 8
    packed = bytearray(byte_count)
    for idx, bit in enumerate(states):
        if bit:
            packed[idx // 8] |= 1 << (idx % 8)
    header = struct.pack(">BBHHB", slave_id, 0x0F, start_addr, len(states), byte_count)
    return append_crc(header + bytes(packed))


def build_write_multiple_registers(
    slave_id: int,
    start_addr: int,
    values: Sequence[int],
) -> bytes:
    """Build a Write Multiple Registers (0x10) RTU frame."""
    _check_slave(slave_id)
    if not values or len(values) > 123:
        raise ModbusError(f"values length must be 1..123, got {len(values)}")
    for v in values:
        if not (0 <= v <= 0xFFFF):
            raise ModbusError(f"register value must be uint16, got {v}")
    header = struct.pack(">BBHHB", slave_id, 0x10, start_addr, len(values), len(values) * 2)
    body = b"".join(struct.pack(">H", v) for v in values)
    return append_crc(header + body)


def parse_read_response(frame: bytes) -> Tuple[int, int, List[int]]:
    """Parse a 0x03/0x04 response frame into (slave_id, func_code, register_values)."""
    if not verify_frame(frame):
        raise ModbusError("Invalid CRC-16 in response frame")
    slave_id, func = frame[0], frame[1]
    if func & 0x80:
        exc_code = frame[2]
        exc_name = EXCEPTION_NAMES.get(exc_code, "Unknown Exception")
        raise ModbusError(f"Modbus exception 0x{exc_code:02X} ({exc_name}) for function 0x{func & 0x7F:02X}")
    byte_count = frame[2]
    data = frame[3:-2]
    if len(data) != byte_count or byte_count % 2 != 0:
        raise ModbusError("Malformed response byte count")
    words = [struct.unpack(">H", data[i : i + 2])[0] for i in range(0, byte_count, 2)]
    return slave_id, func, words


def dissect_rtu_frame(frame: bytes, direction: Optional[str] = None) -> Dict[str, object]:
    """Dissect any raw Modbus RTU frame into a structured dictionary for diagnostics."""
    if len(frame) < 4:
        return {"valid_crc": False, "error": "Frame shorter than 4 bytes", "raw_hex": frame.hex(" ").upper()}

    crc_actual = struct.unpack("<H", frame[-2:])[0]
    crc_expected = crc16_modbus(frame[:-2])
    valid_crc = crc_actual == crc_expected
    slave_id = frame[0]
    func = frame[1]
    pdu = frame[2:-2]

    info: Dict[str, object] = {
        "raw_hex": frame.hex(" ").upper(),
        "slave_id": slave_id,
        "function_code": f"0x{func:02X}",
        "valid_crc": valid_crc,
        "crc_actual": f"0x{crc_actual:04X}",
        "crc_expected": f"0x{crc_expected:04X}",
    }
    if direction:
        info["direction"] = direction

    if func & 0x80:
        base_fn = func & 0x7F
        exc_code = pdu[0] if pdu else -1
        info["is_exception"] = True
        info["function_name"] = FUNCTION_NAMES.get(base_fn, f"Unknown (0x{base_fn:02X})")
        info["exception_code"] = f"0x{exc_code:02X}" if exc_code >= 0 else "N/A"
        info["exception_name"] = EXCEPTION_NAMES.get(exc_code, "Unknown Exception")
        return info

    info["is_exception"] = False
    info["function_name"] = FUNCTION_NAMES.get(func, f"Custom/Unknown (0x{func:02X})")

    # Infer request vs response when direction is not explicitly given
    is_resp = direction.upper() == "RX" if direction else None

    if func in (0x01, 0x02, 0x03, 0x04):
        if (is_resp is True or (is_resp is None and len(pdu) >= 1 and pdu[0] == len(pdu) - 1 and len(pdu) != 4)):
            byte_count = pdu[0]
            payload = pdu[1:]
            info["frame_type"] = "response"
            info["byte_count"] = byte_count
            if func in (0x03, 0x04) and len(payload) % 2 == 0:
                info["registers"] = [struct.unpack(">H", payload[i : i + 2])[0] for i in range(0, len(payload), 2)]
            else:
                bits: List[bool] = []
                for b in payload:
                    for bit_idx in range(8):
                        bits.append(bool((b >> bit_idx) & 1))
                info["bits"] = bits
        elif len(pdu) == 4:
            start, count = struct.unpack(">HH", pdu)
            info["frame_type"] = "request"
            info["start_address"] = f"0x{start:04X}"
            info["count"] = count
    elif func in (0x05, 0x06) and len(pdu) == 4:
        addr, val = struct.unpack(">HH", pdu)
        info["frame_type"] = "response" if is_resp else "request_or_echo"
        info["address"] = f"0x{addr:04X}"
        info["value"] = bool(val == 0xFF00) if func == 0x05 else val
    elif func == 0x10:
        if len(pdu) == 4:
            start, count = struct.unpack(">HH", pdu)
            info["frame_type"] = "response"
            info["start_address"] = f"0x{start:04X}"
            info["count"] = count
        elif len(pdu) >= 5:
            start, count, bc = struct.unpack(">HHB", pdu[:5])
            data = pdu[5:]
            info["frame_type"] = "request"
            info["start_address"] = f"0x{start:04X}"
            info["count"] = count
            info["byte_count"] = bc
            if len(data) == count * 2:
                info["registers"] = [struct.unpack(">H", data[i : i + 2])[0] for i in range(0, len(data), 2)]
    elif func == 0x0F and len(pdu) >= 4:
        start, count = struct.unpack(">HH", pdu[:4])
        info["frame_type"] = "response" if len(pdu) == 4 else "request"
        info["start_address"] = f"0x{start:04X}"
        info["count"] = count

    return info
