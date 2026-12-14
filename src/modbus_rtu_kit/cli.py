"""Command-line interface for modbus-rtu-kit."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Dict, List, Optional

from modbus_rtu_kit import (
    __version__,
    ascii_to_rtu,
    build_read_registers,
    build_write_multiple_registers,
    build_write_single_register,
    crc16_modbus,
    decode_register_map,
    dissect_rtu_frame,
    load_register_map,
    parse_bus_log,
    rtu_to_ascii,
    rtu_to_tcp,
    tcp_to_rtu,
    verify_frame,
)


def _parse_hex(text: str) -> bytes:
    cleaned = text.replace(" ", "").replace("-", "").replace(":", "")
    return bytes.fromhex(cleaned)


def _parse_reg_pairs(spec: str) -> Dict[int, int]:
    out: Dict[int, int] = {}
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        k, v = item.split("=", 1)
        out[int(k.strip(), 0)] = int(v.strip(), 0)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="modbus-kit",
        description="Zero-dependency Modbus RTU/ASCII/TCP codec, dissector, and log analyzer",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_read = sub.add_parser("read", help="Build read holding/input registers RTU frame")
    p_read.add_argument("--slave", type=int, default=1)
    p_read.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    p_read.add_argument("--count", type=int, default=1)
    p_read.add_argument("--func", type=lambda x: int(x, 0), default=0x03)

    p_write = sub.add_parser("write", help="Build write single register RTU frame (0x06)")
    p_write.add_argument("--slave", type=int, default=1)
    p_write.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    p_write.add_argument("--value", type=lambda x: int(x, 0), required=True)

    p_wmulti = sub.add_parser("write-multi", help="Build write multiple registers RTU frame (0x10)")
    p_wmulti.add_argument("--slave", type=int, default=1)
    p_wmulti.add_argument("--addr", type=lambda x: int(x, 0), required=True)
    p_wmulti.add_argument("--values", required=True, help="Comma-separated uint16 values, e.g. 5000,5400")

    p_ver = sub.add_parser("verify", help="Verify CRC-16 of a hex RTU frame")
    p_ver.add_argument("hex_frame")

    p_dis = sub.add_parser("dissect", help="Dissect a hex RTU frame into structured JSON")
    p_dis.add_argument("hex_frame")
    p_dis.add_argument("--dir", choices=["TX", "RX"], default=None)

    p_conv = sub.add_parser("convert", help="Convert between RTU, ASCII, and TCP frames")
    p_conv.add_argument("--from", dest="src_fmt", choices=["rtu", "ascii", "tcp"], required=True)
    p_conv.add_argument("--to", dest="dst_fmt", choices=["rtu", "ascii", "tcp"], required=True)
    p_conv.add_argument("--tid", type=int, default=1, help="Transaction ID for TCP output")
    p_conv.add_argument("frame")

    p_dec = sub.add_parser("decode-map", help="Decode register values using a JSON or CSV map")
    p_dec.add_argument("--map", required=True, help="Path to JSON or CSV register map")
    p_dec.add_argument("--regs", required=True, help="Comma-separated addr=val pairs, e.g. 0x1001=5000,0x1002=5385")

    p_log = sub.add_parser("sniff-log", help="Parse and verify a multi-line RS-485 hex capture log")
    p_log.add_argument("log_file", help="Path to capture text file")
    p_log.add_argument("--map", default=None, help="Optional JSON/CSV register map for response decoding")

    args = parser.parse_args(argv)

    if args.cmd == "read":
        frame = build_read_registers(args.slave, args.addr, args.count, args.func)
        print(json.dumps({"hex": frame.hex(" ").upper(), "crc16": f"0x{crc16_modbus(frame[:-2]):04X}"}, indent=2))
        return 0
    if args.cmd == "write":
        frame = build_write_single_register(args.slave, args.addr, args.value)
        print(json.dumps({"hex": frame.hex(" ").upper(), "crc16": f"0x{crc16_modbus(frame[:-2]):04X}"}, indent=2))
        return 0
    if args.cmd == "write-multi":
        vals = [int(v.strip(), 0) for v in args.values.split(",") if v.strip()]
        frame = build_write_multiple_registers(args.slave, args.addr, vals)
        print(json.dumps({"hex": frame.hex(" ").upper(), "crc16": f"0x{crc16_modbus(frame[:-2]):04X}"}, indent=2))
        return 0
    if args.cmd == "verify":
        raw = _parse_hex(args.hex_frame)
        ok = verify_frame(raw)
        print(json.dumps({"valid": ok, "length": len(raw)}, indent=2))
        return 0 if ok else 2
    if args.cmd == "dissect":
        res = dissect_rtu_frame(_parse_hex(args.hex_frame), direction=args.dir)
        print(json.dumps(res, indent=2))
        return 0 if res.get("valid_crc") else 2
    if args.cmd == "convert":
        tid = args.tid
        if args.src_fmt == "rtu":
            rtu = _parse_hex(args.frame)
        elif args.src_fmt == "ascii":
            rtu = ascii_to_rtu(args.frame)
        else:
            tid, rtu = tcp_to_rtu(_parse_hex(args.frame))

        if args.dst_fmt == "rtu":
            out = {"format": "rtu", "hex": rtu.hex(" ").upper()}
        elif args.dst_fmt == "ascii":
            out = {"format": "ascii", "frame": rtu_to_ascii(rtu).strip()}
        else:
            out = {"format": "tcp", "transaction_id": tid, "hex": rtu_to_tcp(rtu, tid).hex(" ").upper()}
        print(json.dumps(out, indent=2))
        return 0
    if args.cmd == "decode-map":
        defs = load_register_map(args.map)
        store = _parse_reg_pairs(args.regs)
        print(json.dumps(decode_register_map(defs, store), indent=2))
        return 0
    if args.cmd == "sniff-log":
        defs = load_register_map(args.map) if args.map else None
        lines = pathlib.Path(args.log_file).read_text(encoding="utf-8").splitlines()
        res = parse_bus_log(lines, register_defs=defs)
        print(json.dumps(res, indent=2))
        return 0 if res["invalid_crc_frames"] == 0 else 2

    return 1


if __name__ == "__main__":
    sys.exit(main())
