"""Modbus RTU frame encoding, decoding, and CRC-16 verification."""

from __future__ import annotations

import struct
from typing import List, Sequence, Tuple


class ModbusError(ValueError):
    """Raised when a Modbus RTU frame is malformed or fails CRC verification."""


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


def build_read_registers(
    slave_id: int,
    start_addr: int,
    count: int,
    function_code: int = 0x03,
) -> bytes:
    """Build a Read Holding (0x03) or Read Input (0x04) Registers RTU frame."""
    if not (1 <= slave_id <= 247):
        raise ModbusError(f"slave_id must be in 1..247, got {slave_id}")
    if function_code not in (0x03, 0x04):
        raise ModbusError(f"Unsupported read function code: 0x{function_code:02X}")
    if not (0 <= start_addr <= 0xFFFF):
        raise ModbusError(f"start_addr out of range: {start_addr}")
    if not (1 <= count <= 125):
        raise ModbusError(f"count must be in 1..125, got {count}")
    return append_crc(struct.pack(">BBHH", slave_id, function_code, start_addr, count))


def build_write_single_register(slave_id: int, addr: int, value: int) -> bytes:
    """Build a Write Single Register (0x06) RTU frame."""
    if not (1 <= slave_id <= 247):
        raise ModbusError(f"slave_id must be in 1..247, got {slave_id}")
    if not (0 <= addr <= 0xFFFF):
        raise ModbusError(f"addr out of range: {addr}")
    if not (0 <= value <= 0xFFFF):
        raise ModbusError(f"value must be uint16, got {value}")
    return append_crc(struct.pack(">BBHH", slave_id, 0x06, addr, value))


def build_write_multiple_registers(
    slave_id: int,
    start_addr: int,
    values: Sequence[int],
) -> bytes:
    """Build a Write Multiple Registers (0x10) RTU frame."""
    if not (1 <= slave_id <= 247):
        raise ModbusError(f"slave_id must be in 1..247, got {slave_id}")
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
        raise ModbusError(f"Modbus exception 0x{frame[2]:02X} for function 0x{func & 0x7F:02X}")
    byte_count = frame[2]
    data = frame[3:-2]
    if len(data) != byte_count or byte_count % 2 != 0:
        raise ModbusError("Malformed response byte count")
    words = [struct.unpack(">H", data[i : i + 2])[0] for i in range(0, byte_count, 2)]
    return slave_id, func, words
