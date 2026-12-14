"""In-memory Modbus RTU slave simulator for offline firmware & HMI testing."""

from __future__ import annotations

import struct
from typing import Dict, Optional

from modbus_rtu_kit.codec import ModbusError, append_crc, verify_frame


class MockModbusSlave:
    def __init__(self, slave_id: int = 1, registers: Optional[Dict[int, int]] = None) -> None:
        self.slave_id = slave_id
        self.holding: Dict[int, int] = dict(registers or {})

    def handle_frame(self, frame: bytes) -> Optional[bytes]:
        if not verify_frame(frame):
            raise ModbusError("Invalid CRC-16 in request frame")
        addr = frame[0]
        if addr != self.slave_id:
            return None
        func = frame[1]
        if func in (0x03, 0x04):
            start, count = struct.unpack(">HH", frame[2:6])
            words = [self.holding.get(start + i, 0) & 0xFFFF for i in range(count)]
            body = b"".join(struct.pack(">H", w) for w in words)
            return append_crc(struct.pack(">BBB", addr, func, len(body)) + body)
        if func == 0x06:
            reg_addr, value = struct.unpack(">HH", frame[2:6])
            self.holding[reg_addr] = value
            return frame
        if func == 0x10:
            start, count, byte_count = struct.unpack(">HHB", frame[2:7])
            if byte_count != count * 2:
                return append_crc(struct.pack(">BBB", addr, func | 0x80, 0x03))
            for i in range(count):
                val = struct.unpack(">H", frame[7 + i * 2 : 9 + i * 2])[0]
                self.holding[start + i] = val
            return append_crc(struct.pack(">BBHH", addr, func, start, count))
        return append_crc(struct.pack(">BBB", addr, func | 0x80, 0x01))
