import io
import json
import pathlib
import unittest
from contextlib import redirect_stdout

from modbus_rtu_kit import (
    MockModbusSlave,
    ModbusError,
    build_read_registers,
    build_write_multiple_registers,
    build_write_single_register,
    crc16_modbus,
    decode_register_map,
    load_register_map,
    parse_read_response,
    verify_frame,
)
from modbus_rtu_kit.cli import main


class TestModbusRtuKit(unittest.TestCase):
    def test_standard_vector(self):
        frame = build_read_registers(1, 0, 10)
        self.assertEqual(frame.hex().upper(), "01030000000AC5CD")
        self.assertEqual(crc16_modbus(frame[:-2]), 0xCDC5)
        self.assertTrue(verify_frame(frame))

    def test_mock_slave_roundtrip(self):
        slave = MockModbusSlave(1, {0x1000: 1, 0x1001: 5000})
        resp = slave.handle_frame(build_read_registers(1, 0x1000, 2))
        self.assertEqual(parse_read_response(resp), (1, 0x03, [1, 5000]))
        slave.handle_frame(build_write_single_register(1, 0x1001, 4200))
        slave.handle_frame(build_write_multiple_registers(1, 0x1002, [5400, 1200]))
        self.assertEqual(slave.holding[0x1001], 4200)
        self.assertEqual(slave.holding[0x1003], 1200)

    def test_register_map_decode(self):
        defs = load_register_map(pathlib.Path(__file__).resolve().parents[1] / "examples" / "vfd_registers.json")
        decoded = decode_register_map(defs, {4096: 5, 4097: 5000, 4098: 5385, 4099: 1850, 4100: 0xFFCE})
        self.assertEqual(decoded["output_frequency"]["value"], 50.0)
        self.assertEqual(decoded["heatsink_temp"]["value"], -5.0)

    def test_cli(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["read", "--slave", "1", "--addr", "0", "--count", "10"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(buf.getvalue())["hex"], "01 03 00 00 00 0A C5 CD")

    def test_invalid_slave(self):
        with self.assertRaises(ModbusError):
            build_read_registers(0, 0, 1)


if __name__ == "__main__":
    unittest.main()
