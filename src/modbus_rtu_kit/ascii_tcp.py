"""Modbus ASCII (LRC-8) and Modbus TCP (MBAP) codecs and RTU converters."""

from __future__ import annotations

import struct
from typing import Tuple

from modbus_rtu_kit.codec import ModbusError, append_crc, verify_frame


def lrc8(data: bytes | bytearray) -> int:
    """Compute Modbus ASCII Longitudinal Redundancy Check (two's complement of 8-bit sum)."""
    return (-sum(data)) & 0xFF


def rtu_to_ascii(rtu_frame: bytes) -> str:
    """Convert a valid Modbus RTU frame into a Modbus ASCII frame string."""
    if not verify_frame(rtu_frame):
        raise ModbusError("Invalid CRC-16 in source RTU frame")
    addr_pdu = rtu_frame[:-2]
    chk = lrc8(addr_pdu)
    return ":" + (addr_pdu + bytes([chk])).hex().upper() + "\r\n"


def ascii_to_rtu(ascii_frame: str) -> bytes:
    """Parse and verify a Modbus ASCII frame and return the equivalent RTU frame."""
    cleaned = ascii_frame.strip()
    if not cleaned.startswith(":"):
        raise ModbusError("Modbus ASCII frame must start with ':'")
    hex_body = cleaned[1:]
    if len(hex_body) < 6 or len(hex_body) % 2 != 0:
        raise ModbusError("Malformed Modbus ASCII payload length")
    try:
        raw = bytes.fromhex(hex_body)
    except ValueError as exc:
        raise ModbusError(f"Invalid hex in Modbus ASCII frame: {exc}") from exc
    addr_pdu, actual_lrc = raw[:-1], raw[-1]
    if lrc8(addr_pdu) != actual_lrc:
        raise ModbusError(f"Invalid LRC: expected 0x{lrc8(addr_pdu):02X}, got 0x{actual_lrc:02X}")
    return append_crc(addr_pdu)


def rtu_to_tcp(rtu_frame: bytes, transaction_id: int = 1) -> bytes:
    """Convert a valid Modbus RTU frame into a Modbus TCP (MBAP) frame."""
    if not verify_frame(rtu_frame):
        raise ModbusError("Invalid CRC-16 in source RTU frame")
    if not (0 <= transaction_id <= 0xFFFF):
        raise ModbusError(f"transaction_id must be uint16, got {transaction_id}")
    unit_and_pdu = rtu_frame[:-2]
    mbap = struct.pack(">HHH", transaction_id, 0x0000, len(unit_and_pdu))
    return mbap + unit_and_pdu


def tcp_to_rtu(tcp_frame: bytes) -> Tuple[int, bytes]:
    """Convert a Modbus TCP (MBAP) frame into (transaction_id, rtu_frame)."""
    if len(tcp_frame) < 8:
        raise ModbusError("Modbus TCP frame must be at least 8 bytes")
    tid, proto_id, length = struct.unpack(">HHH", tcp_frame[:6])
    if proto_id != 0x0000:
        raise ModbusError(f"Unsupported Modbus TCP protocol_id: 0x{proto_id:04X}")
    unit_and_pdu = tcp_frame[6:]
    if len(unit_and_pdu) != length:
        raise ModbusError(f"MBAP length mismatch: header={length}, actual={len(unit_and_pdu)}")
    return tid, append_crc(unit_and_pdu)
