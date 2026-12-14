"""Command-line interface for modbus-rtu-kit."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from modbus_rtu_kit import (
    __version__,
    build_read_registers,
    build_write_single_register,
    crc16_modbus,
    verify_frame,
)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="modbus-kit", description="Modbus RTU codec & CRC CLI")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_read = sub.add_parser("read", help="Build read holding/input registers frame")
    p_read.add_argument("--slave", type=int, default=1)
    p_read.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    p_read.add_argument("--count", type=int, default=1)
    p_read.add_argument("--func", type=lambda x: int(x, 0), default=0x03)

    p_write = sub.add_parser("write", help="Build write single register frame (0x06)")
    p_write.add_argument("--slave", type=int, default=1)
    p_write.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    p_write.add_argument("--value", type=lambda x: int(x, 0), required=True)

    p_ver = sub.add_parser("verify", help="Verify CRC-16 of a hex RTU frame")
    p_ver.add_argument("hex_frame")

    args = parser.parse_args(argv)
    if args.cmd == "read":
        frame = build_read_registers(args.slave, args.addr, args.count, args.func)
        print(json.dumps({"hex": frame.hex(" ").upper(), "crc16": f"0x{crc16_modbus(frame[:-2]):04X}"}, indent=2))
        return 0
    if args.cmd == "write":
        frame = build_write_single_register(args.slave, args.addr, args.value)
        print(json.dumps({"hex": frame.hex(" ").upper(), "crc16": f"0x{crc16_modbus(frame[:-2]):04X}"}, indent=2))
        return 0
    if args.cmd == "verify":
        raw = bytes.fromhex(args.hex_frame.replace(" ", ""))
        ok = verify_frame(raw)
        print(json.dumps({"valid": ok, "length": len(raw)}, indent=2))
        return 0 if ok else 2
    return 1


if __name__ == "__main__":
    sys.exit(main())
