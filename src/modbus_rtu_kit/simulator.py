"""In-memory Modbus RTU slave simulator supporting coils, discrete inputs, and registers."""

from __future__ import annotations

import struct
from typing import Dict, Optional

from modbus_rtu_kit.codec import ModbusError, append_crc, verify_frame


class MockModbusSlave:
    def __init__(
        self,
        slave_id: int = 1,
        registers: Optional[Dict[int, int]] = None,
        input_registers: Optional[Dict[int, int]] = None,
        coils: Optional[Dict[int, bool]] = None,
        discrete_inputs: Optional[Dict[int, bool]] = None,
    ) -> None:
        self.slave_id = slave_id
        self.holding: Dict[int, int] = dict(registers or {})
        self.inputs: Dict[int, int] = dict(input_registers or {})
        self.coils: Dict[int, bool] = dict(coils or {})
        self.discrete_inputs: Dict[int, bool] = dict(discrete_inputs or {})

    def _exception(self, addr: int, func: int, exc_code: int) -> bytes:
        return append_crc(struct.pack(">BBB", addr, func | 0x80, exc_code))

    def handle_frame(self, frame: bytes) -> Optional[bytes]:
        if not verify_frame(frame):
            raise ModbusError("Invalid CRC-16 in request frame")
        addr = frame[0]
        if addr != self.slave_id and addr != 0:
            return None
        func = frame[1]
        is_broadcast = addr == 0

        if func in (0x01, 0x02):
            if is_broadcast:
                return None
            start, count = struct.unpack(">HH", frame[2:6])
            if not (1 <= count <= 2000):
                return self._exception(addr, func, 0x03)
            store = self.coils if func == 0x01 else self.discrete_inputs
            byte_count = (count + 7) // 8
            packed = bytearray(byte_count)
            for i in range(count):
                if store.get(start + i, False):
                    packed[i // 8] |= 1 << (i % 8)
            return append_crc(struct.pack(">BBB", addr, func, byte_count) + bytes(packed))

        if func in (0x03, 0x04):
            if is_broadcast:
                return None
            start, count = struct.unpack(">HH", frame[2:6])
            if not (1 <= count <= 125):
                return self._exception(addr, func, 0x03)
            store = self.holding if func == 0x03 else self.inputs
            words = [store.get(start + i, 0) & 0xFFFF for i in range(count)]
            body = b"".join(struct.pack(">H", w) for w in words)
            return append_crc(struct.pack(">BBB", addr, func, len(body)) + body)

        if func == 0x05:
            reg_addr, raw_val = struct.unpack(">HH", frame[2:6])
            if raw_val not in (0x0000, 0xFF00):
                return None if is_broadcast else self._exception(addr, func, 0x03)
            self.coils[reg_addr] = raw_val == 0xFF00
            return None if is_broadcast else frame

        if func == 0x06:
            reg_addr, value = struct.unpack(">HH", frame[2:6])
            self.holding[reg_addr] = value
            return None if is_broadcast else frame

        if func == 0x0F:
            start, count, byte_count = struct.unpack(">HHB", frame[2:7])
            if byte_count != (count + 7) // 8:
                return None if is_broadcast else self._exception(addr, func, 0x03)
            payload = frame[7 : 7 + byte_count]
            for i in range(count):
                self.coils[start + i] = bool((payload[i // 8] >> (i % 8)) & 1)
            return None if is_broadcast else append_crc(struct.pack(">BBHH", addr, func, start, count))

        if func == 0x10:
            start, count, byte_count = struct.unpack(">HHB", frame[2:7])
            if byte_count != count * 2:
                return None if is_broadcast else self._exception(addr, func, 0x03)
            for i in range(count):
                val = struct.unpack(">H", frame[7 + i * 2 : 9 + i * 2])[0]
                self.holding[start + i] = val
            return None if is_broadcast else append_crc(struct.pack(">BBHH", addr, func, start, count))

        return None if is_broadcast else self._exception(addr, func, 0x01)
