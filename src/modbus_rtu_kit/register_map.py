"""Typed JSON register map loader and engineering-unit decoder."""

from __future__ import annotations

import json
import pathlib
import struct
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence

from modbus_rtu_kit.codec import ModbusError


@dataclass(frozen=True)
class RegisterDef:
    name: str
    address: int
    data_type: str = "uint16"
    scale: float = 1.0
    unit: str = ""
    description: str = ""

    @property
    def word_count(self) -> int:
        if self.data_type in ("uint16", "int16"):
            return 1
        if self.data_type in ("uint32", "int32", "float32"):
            return 2
        raise ModbusError(f"Unsupported data_type: {self.data_type}")

    def decode(self, raw_words: Sequence[int]) -> float | int:
        if len(raw_words) != self.word_count:
            raise ModbusError(f"Register '{self.name}' expects {self.word_count} word(s)")
        raw_bytes = b"".join(struct.pack(">H", w & 0xFFFF) for w in raw_words)
        fmt_map = {
            "uint16": ">H",
            "int16": ">h",
            "uint32": ">I",
            "int32": ">i",
            "float32": ">f",
        }
        val = struct.unpack(fmt_map[self.data_type], raw_bytes)[0]
        if self.scale == 1.0 and self.data_type != "float32":
            return int(val)
        return round(float(val) * self.scale, 6)


def load_register_map(path: str | pathlib.Path) -> List[RegisterDef]:
    raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    return [RegisterDef(**entry) for entry in raw["registers"]]


def decode_register_map(
    defs: Iterable[RegisterDef],
    register_store: Dict[int, int],
) -> Dict[str, Dict[str, object]]:
    result: Dict[str, Dict[str, object]] = {}
    for reg in defs:
        words = [register_store.get(reg.address + i, 0) for i in range(reg.word_count)]
        result[reg.name] = {
            "address": f"0x{reg.address:04X}",
            "value": reg.decode(words),
            "unit": reg.unit,
            "description": reg.description,
        }
    return result
