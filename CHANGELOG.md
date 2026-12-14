# Changelog

All notable changes to `modbus-rtu-kit` are documented in this file.

## [0.2.0] - 2026-12-14

### Added
- **Modbus ASCII & TCP codecs** (`ascii_tcp.py`): LRC-8 calculation/verification and lossless RTU <-> ASCII <-> TCP (MBAP) frame conversion (`modbus-kit convert`).
- **Frame dissector** (`dissect_rtu_frame` / `modbus-kit dissect`): Auto-dissects raw RTU requests, responses, and exception frames into structured JSON with human-readable function and exception names.
- **RS-485 hex capture log analyzer** (`parse_bus_log` / `modbus-kit sniff-log`): Parses multi-line `TX`/`RX` captures, verifies CRC-16, pairs requests with responses, and decodes registers via JSON/CSV device maps.
- **Bit & coil function codes**: `0x01` (Read Coils), `0x02` (Read Discrete Inputs), `0x05` (Write Single Coil), `0x0F` (Write Multiple Coils) in both codec and `MockModbusSlave`, plus broadcast (`slave_id=0`) write handling.
- **Multi-endian 32-bit register decoding**: Full support for `ABCD`, `CDAB`, `BADC`, and `DCBA` byte/word orders, linear `offset`, and CSV register-map loading (`load_register_map`).
- **Additional device examples**: 3-phase power meter JSON (`examples/power_meter_registers.json`), PID temperature controller CSV (`examples/temp_controller_registers.csv`), and RS-485 bus capture log (`examples/sample_bus_capture.log`).
- Project governance docs: `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, and GitHub issue templates.

## [0.1.0] - 2026-12-14

### Added
- Initial release with zero-dependency Modbus RTU frame builders (`0x03`, `0x04`, `0x06`, `0x10`), CRC-16 verifier, JSON register-map decoder, in-memory `MockModbusSlave`, and `modbus-kit` CLI.
