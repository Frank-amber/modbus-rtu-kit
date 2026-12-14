# modbus-rtu-kit

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](pyproject.toml)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](pyproject.toml)

A **zero-dependency** Python library and CLI toolkit for industrial **Modbus RTU, ASCII, and TCP** debugging, protocol frame dissection, RS-485 bus capture log analysis, typed register-map decoding, and offline slave simulation.

零依赖 Python 工业 **Modbus RTU / ASCII / TCP** 调试工具库与命令行工具，支持帧构建与 CRC-16/LRC 校验、帧结构剖析、RS-485 串口抓包日志批量解码、多字节序寄存器表解析以及离线从机模拟。

---

## Features / 核心特性

- **Full Core Modbus Function Codes**: Coils (`0x01`/`0x05`/`0x0F`), Discrete Inputs (`0x02`), Holding Registers (`0x03`/`0x06`/`0x10`), Input Registers (`0x04`), plus human-readable Exception Code decoding (`0x01`–`0x0B`).
- **RTU / ASCII / TCP Conversion**: CRC-16/MODBUS (`0xA001`), LRC-8 for Modbus ASCII, and 7-byte MBAP headers for Modbus TCP with lossless round-trip conversion.
- **Frame Dissector (`dissect`)**: Turn any raw hex dump into structured JSON showing slave ID, function name, CRC check, register/bit payload, or exception cause.
- **RS-485 Bus Capture Analyzer (`sniff-log`)**: Batch-verify multi-line `TX`/`RX` serial captures, flag CRC errors, pair requests with responses, and auto-decode engineering units from a device register map.
- **Typed JSON & CSV Register Maps**: Decode `uint16`, `int16`, `uint32`, `int32`, and `float32` with all 4 industrial 32-bit byte/word orders (`ABCD`, `CDAB`, `BADC`, `DCBA`), scale, and offset.
- **In-Memory Mock Slave (`MockModbusSlave`)**: Test HMI, SCADA, or firmware Modbus masters offline without physical RS-485 hardware.

---

## Installation / 安装

```bash
git clone https://github.com/Frank-amber/modbus-rtu-kit.git
cd modbus-rtu-kit
pip install -e .
```

Or install directly from a GitHub Release wheel (`.whl`).

---

## CLI Quick Start / 命令行示例

### 1. Build, Verify & Dissect RTU Frames

```bash
# Build Read Holding Registers (0x03) frame
modbus-kit read --slave 1 --addr 0x0000 --count 10

# Build Write Multiple Registers (0x10) frame
modbus-kit write-multi --slave 1 --addr 0x1000 --values 5000,5400

# Verify CRC-16
modbus-kit verify "01 03 00 00 00 0A C5 CD"

# Dissect any raw RTU frame
modbus-kit dissect "01 03 00 00 00 0A C5 CD" --dir TX
```

### 2. Convert Between RTU, ASCII, and TCP

```bash
modbus-kit convert --from rtu --to ascii "01 03 00 00 00 0A C5 CD"
modbus-kit convert --from rtu --to tcp --tid 7 "01 03 00 00 00 0A C5 CD"
```

### 3. Decode Device Register Maps (JSON / CSV)

```bash
modbus-kit decode-map \
  --map examples/vfd_registers.json \
  --regs 0x1001=5000,0x1002=5385,0x1003=1850,0x1004=450
```

### 4. Analyze RS-485 Serial Sniffer Logs

```bash
modbus-kit sniff-log examples/sample_bus_capture.log --map examples/vfd_registers.json
```

---

## Python API Example

```python
from modbus_rtu_kit import (
    MockModbusSlave,
    build_read_registers,
    parse_read_response,
    rtu_to_tcp,
)

slave = MockModbusSlave(slave_id=1, registers={0x1000: 0x0005, 0x1001: 5000})
req = build_read_registers(slave_id=1, start_addr=0x1000, count=2)
resp = slave.handle_frame(req)

slave_id, func, words = parse_read_response(resp)
print(words)  # [5, 5000]
print(rtu_to_tcp(req, transaction_id=1).hex(" ").upper())
```

---

## Included Example Profiles (`examples/`)

- [`examples/vfd_registers.json`](examples/vfd_registers.json) — Industrial VFD / inverter status & telemetry map
- [`examples/power_meter_registers.json`](examples/power_meter_registers.json) — 3-phase power meter (`float32` `ABCD` & `CDAB`)
- [`examples/temp_controller_registers.csv`](examples/temp_controller_registers.csv) — PID temperature controller in CSV format
- [`examples/sample_bus_capture.log`](examples/sample_bus_capture.log) — Sample RS-485 TX/RX capture log

---

## Running Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Contributing & Security

- See [CONTRIBUTING.md](CONTRIBUTING.md) for development guidelines.
- See [SECURITY.md](SECURITY.md) for vulnerability reporting.
- See [CHANGELOG.md](CHANGELOG.md) for release notes.

## License

MIT License — see [LICENSE](LICENSE).
