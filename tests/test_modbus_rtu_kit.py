import io
import json
import pathlib
import struct
import unittest
from contextlib import redirect_stdout

from modbus_rtu_kit import (
    MockModbusSlave,
    ModbusError,
    RegisterDef,
    append_crc,
    ascii_to_rtu,
    build_read_bits,
    build_read_registers,
    build_write_multiple_coils,
    build_write_multiple_registers,
    build_write_single_coil,
    build_write_single_register,
    crc16_modbus,
    decode_register_map,
    dissect_rtu_frame,
    load_register_map,
    lrc8,
    parse_bus_log,
    parse_read_response,
    rtu_to_ascii,
    rtu_to_tcp,
    tcp_to_rtu,
    verify_frame,
)
from modbus_rtu_kit.cli import main

EXAMPLES_DIR = pathlib.Path(__file__).resolve().parents[1] / "examples"


class TestModbusCodecAndDissect(unittest.TestCase):
    def test_standard_crc16_vector(self):
        frame = build_read_registers(1, 0, 10)
        self.assertEqual(frame.hex().upper(), "01030000000AC5CD")
        self.assertEqual(crc16_modbus(frame[:-2]), 0xCDC5)
        self.assertTrue(verify_frame(frame))

    def test_dissect_request_response_and_exception(self):
        req = build_read_registers(1, 0x1000, 2)
        d_req = dissect_rtu_frame(req, direction="TX")
        self.assertTrue(d_req["valid_crc"])
        self.assertEqual(d_req["frame_type"], "request")
        self.assertEqual(d_req["start_address"], "0x1000")

        slave = MockModbusSlave(1, {0x1000: 0x0001, 0x1001: 5000})
        resp = slave.handle_frame(req)
        d_resp = dissect_rtu_frame(resp, direction="RX")
        self.assertEqual(d_resp["frame_type"], "response")
        self.assertEqual(d_resp["registers"], [1, 5000])

        exc_frame = append_crc(bytes([1, 0x83, 0x02]))
        d_exc = dissect_rtu_frame(exc_frame)
        self.assertTrue(d_exc["is_exception"])
        self.assertEqual(d_exc["exception_name"], "Illegal Data Address")
        with self.assertRaises(ModbusError):
            parse_read_response(exc_frame)

    def test_coils_and_discrete_inputs_simulator(self):
        slave = MockModbusSlave(
            slave_id=2,
            coils={0: True, 1: False, 2: True},
            discrete_inputs={10: True, 11: True},
        )
        r_bits = slave.handle_frame(build_read_bits(2, 0, 3, function_code=0x01))
        d_bits = dissect_rtu_frame(r_bits, direction="RX")
        self.assertEqual(d_bits["bits"][:3], [True, False, True])

        slave.handle_frame(build_write_single_coil(2, 1, True))
        self.assertTrue(slave.coils[1])

        slave.handle_frame(build_write_multiple_coils(2, 4, [True, False, True, True]))
        self.assertEqual([slave.coils[4], slave.coils[5], slave.coils[6], slave.coils[7]], [True, False, True, True])

        # Broadcast write updates state and returns None
        self.assertIsNone(slave.handle_frame(build_write_single_register(0, 0x0010, 777)))
        self.assertEqual(slave.holding[0x0010], 777)


class TestAsciiAndTcp(unittest.TestCase):
    def test_rtu_ascii_roundtrip(self):
        rtu = build_read_registers(1, 0x0000, 10)
        asc = rtu_to_ascii(rtu)
        self.assertTrue(asc.startswith(":01030000000A"))
        self.assertTrue(asc.endswith("\r\n"))
        self.assertEqual(lrc8(rtu[:-2]), int(asc.strip()[-2:], 16))
        self.assertEqual(ascii_to_rtu(asc), rtu)

    def test_rtu_tcp_roundtrip(self):
        rtu = build_write_multiple_registers(1, 0x1000, [5000, 5400])
        tcp = rtu_to_tcp(rtu, transaction_id=42)
        tid, back = tcp_to_rtu(tcp)
        self.assertEqual(tid, 42)
        self.assertEqual(back, rtu)


class TestRegisterMapsAndByteOrders(unittest.TestCase):
    def test_word_and_byte_orders_float32(self):
        # 380.5 in IEEE-754 big-endian float32
        raw = struct.pack(">f", 380.5)
        w_hi, w_lo = struct.unpack(">HH", raw)

        r_abcd = RegisterDef("v_abcd", 0, "float32", byte_order="ABCD")
        r_cdab = RegisterDef("v_cdab", 0, "float32", byte_order="CDAB")
        self.assertAlmostEqual(r_abcd.decode([w_hi, w_lo]), 380.5, places=4)
        self.assertAlmostEqual(r_cdab.decode([w_lo, w_hi]), 380.5, places=4)

    def test_load_json_and_csv_maps(self):
        vfd_defs = load_register_map(EXAMPLES_DIR / "vfd_registers.json")
        decoded = decode_register_map(vfd_defs, {4096: 5, 4097: 5000, 4098: 5385, 4099: 1850, 4100: 0xFFCE})
        self.assertEqual(decoded["output_frequency"]["value"], 50.0)
        self.assertEqual(decoded["heatsink_temp"]["value"], -5.0)

        csv_defs = load_register_map(EXAMPLES_DIR / "temp_controller_registers.csv")
        csv_dec = decode_register_map(csv_defs, {0: 625, 1: 650, 2: 450, 3: 0})
        self.assertEqual(csv_dec["pv_temperature"]["value"], 62.5)
        self.assertEqual(csv_dec["output_duty"]["value"], 45.0)


class TestBusLogAndCLI(unittest.TestCase):
    def _run_cli(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(argv)
        return code, json.loads(buf.getvalue())

    def test_parse_bus_log_pairs_and_decodes(self):
        req = build_read_registers(1, 0x1000, 5)
        slave = MockModbusSlave(1, {0x1000: 5, 0x1001: 5000, 0x1002: 5385, 0x1003: 1850, 0x1004: 450})
        resp = slave.handle_frame(req)
        lines = [
            f"[09:00:01.000] TX: {req.hex(' ').upper()}",
            f"[09:00:01.010] RX: {resp.hex(' ').upper()}",
        ]
        vfd_defs = load_register_map(EXAMPLES_DIR / "vfd_registers.json")
        report = parse_bus_log(lines, register_defs=vfd_defs)
        self.assertEqual(report["total_frames"], 2)
        self.assertEqual(report["invalid_crc_frames"], 0)
        self.assertEqual(report["frames"][1]["decoded"]["output_frequency"]["value"], 50.0)
        self.assertEqual(report["frames"][1]["decoded"]["heatsink_temp"]["value"], 45.0)

    def test_cli_commands(self):
        code, data = self._run_cli(["read", "--slave", "1", "--addr", "0", "--count", "10"])
        self.assertEqual(code, 0)
        self.assertEqual(data["hex"], "01 03 00 00 00 0A C5 CD")

        code, asc = self._run_cli(["convert", "--from", "rtu", "--to", "ascii", data["hex"]])
        self.assertEqual(code, 0)
        self.assertTrue(asc["frame"].startswith(":01030000000A"))

        code, tcp = self._run_cli(["convert", "--from", "rtu", "--to", "tcp", "--tid", "7", data["hex"]])
        self.assertEqual(code, 0)
        self.assertEqual(tcp["transaction_id"], 7)

        code, dis = self._run_cli(["dissect", data["hex"], "--dir", "TX"])
        self.assertEqual(code, 0)
        self.assertEqual(dis["function_name"], "Read Holding Registers")

        code, dec = self._run_cli(
            ["decode-map", "--map", str(EXAMPLES_DIR / "vfd_registers.json"), "--regs", "0x1001=5000,0x1002=5385"]
        )
        self.assertEqual(code, 0)
        self.assertEqual(dec["output_frequency"]["value"], 50.0)


if __name__ == "__main__":
    unittest.main()
