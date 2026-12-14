"""modbus_rtu_kit - Zero-dependency Python Modbus RTU codec, decoder, and simulator."""

from modbus_rtu_kit.codec import (
    ModbusError,
    append_crc,
    build_read_registers,
    build_write_multiple_registers,
    build_write_single_register,
    crc16_modbus,
    parse_read_response,
    verify_frame,
)
from modbus_rtu_kit.register_map import RegisterDef, decode_register_map, load_register_map
from modbus_rtu_kit.simulator import MockModbusSlave

__version__ = "0.1.0"
__all__ = [
    "__version__",
    "ModbusError",
    "crc16_modbus",
    "append_crc",
    "verify_frame",
    "build_read_registers",
    "build_write_single_register",
    "build_write_multiple_registers",
    "parse_read_response",
    "RegisterDef",
    "load_register_map",
    "decode_register_map",
    "MockModbusSlave",
]
