"""Typed JSON/CSV register map loader and multi-endian engineering-unit decoder."""

from __future__ import annotations

import csv
import json
import pathlib
import struct
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence

from modbus_rtu_kit.codec import ModbusError

VALID_BYTE_ORDERS = ("ABCD", "CDAB", "BADC", "DCBA")


def _reorder_32bit(raw_words: Sequence[int], byte_order: str) -> bytes:
    if byte_order not in VALID_BYTE_ORDERS:
        raise ModbusError(f"Unsupported byte_order '{byte_order}'. Choose from {VALID_BYTE_ORDERS}")
    b0, b1 = (raw_words[0] >> 8) & 0xFF, raw_words[0] & 0xFF
    b2, b3 = (raw_words[1] >> 8) & 0xFF, raw_words[1] & 0xFF
    # Map incoming bytes (labeled A, B, C, D in wire order) into big-endian ABCD
    if byte_order == "ABCD":
        return bytes([b0, b1, b2, b3])
    if byte_order == "CDAB":
        return bytes([b2, b3, b0, b1])
    if byte_order == "BADC":
        return bytes([b1, b0, b3, b2])
    return bytes([b3, b2, b1, b0])  # DCBA


@dataclass(frozen=True)
class RegisterDef:
    name: str
    address: int
    data_type: str = "uint16"  # uint16, int16, uint32, int32, float32
    scale: float = 1.0
    offset: float = 0.0
    unit: str = ""
    byte_order: str = "ABCD"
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
            raise ModbusError(f"Register '{self.name}' expects {self.word_count} word(s), got {len(raw_words)}")
        if self.word_count == 1:
            raw_bytes = struct.pack(">H", raw_words[0] & 0xFFFF)
        else:
            raw_bytes = _reorder_32bit(raw_words, self.byte_order.upper())

        fmt_map = {
            "uint16": ">H",
            "int16": ">h",
            "uint32": ">I",
            "int32": ">i",
            "float32": ">f",
        }
        val = struct.unpack(fmt_map[self.data_type], raw_bytes)[0]
        if self.scale == 1.0 and self.offset == 0.0 and self.data_type != "float32":
            return int(val)
        return round(float(val) * self.scale + self.offset, 6)


def load_register_map(path: str | pathlib.Path) -> List[RegisterDef]:
    """Load register definitions from a JSON or CSV file."""
    file_path = pathlib.Path(path)
    if file_path.suffix.lower() == ".csv":
        defs: List[RegisterDef] = []
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                defs.append(
                    RegisterDef(
                        name=row["name"].strip(),
                        address=int(row["address"].strip(), 0),
                        data_type=row.get("data_type", "uint16").strip() or "uint16",
                        scale=float(row.get("scale") or 1.0),
                        offset=float(row.get("offset") or 0.0),
                        unit=row.get("unit", "").strip(),
                        byte_order=(row.get("byte_order") or "ABCD").strip().upper(),
                        description=row.get("description", "").strip(),
                    )
                )
        return defs

    raw = json.loads(file_path.read_text(encoding="utf-8"))
    out: List[RegisterDef] = []
    for entry in raw["registers"]:
        addr = entry["address"]
        if isinstance(addr, str):
            addr = int(addr, 0)
        out.append(
            RegisterDef(
                name=entry["name"],
                address=addr,
                data_type=entry.get("data_type", "uint16"),
                scale=float(entry.get("scale", 1.0)),
                offset=float(entry.get("offset", 0.0)),
                unit=entry.get("unit", ""),
                byte_order=entry.get("byte_order", "ABCD"),
                description=entry.get("description", ""),
            )
        )
    return out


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
