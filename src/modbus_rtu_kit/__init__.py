"""modbus_rtu_kit - Zero-dependency Python Modbus RTU/ASCII/TCP codec, decoder, and simulator."""

from modbus_rtu_kit.ascii_tcp import ascii_to_rtu, lrc8, rtu_to_ascii, rtu_to_tcp, tcp_to_rtu
from modbus_rtu_kit.codec import (
    EXCEPTION_NAMES,
    FUNCTION_NAMES,
    ModbusError,
    append_crc,
    build_read_bits,
    build_read_registers,
    build_write_multiple_coils,
    build_write_multiple_registers,
    build_write_single_coil,
    build_write_single_register,
    crc16_modbus,
    dissect_rtu_frame,
    parse_read_response,
    verify_frame,
)
from modbus_rtu_kit.log_parser import extract_hex_bytes, parse_bus_log
from modbus_rtu_kit.register_map import (
    VALID_BYTE_ORDERS,
    RegisterDef,
    decode_register_map,
    load_register_map,
)
from modbus_rtu_kit.simulator import MockModbusSlave

__version__ = "0.2.0"
__all__ = [
    "__version__",
    "ModbusError",
    "FUNCTION_NAMES",
    "EXCEPTION_NAMES",
    "VALID_BYTE_ORDERS",
    "crc16_modbus",
    "lrc8",
    "append_crc",
    "verify_frame",
    "build_read_bits",
    "build_read_registers",
    "build_write_single_coil",
    "build_write_single_register",
    "build_write_multiple_coils",
    "build_write_multiple_registers",
    "parse_read_response",
    "dissect_rtu_frame",
    "rtu_to_ascii",
    "ascii_to_rtu",
    "rtu_to_tcp",
    "tcp_to_rtu",
    "RegisterDef",
    "load_register_map",
    "decode_register_map",
    "MockModbusSlave",
    "extract_hex_bytes",
    "parse_bus_log",
]
