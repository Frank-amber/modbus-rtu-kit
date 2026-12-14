# modbus-rtu-kit

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-3776AB.svg)](pyproject.toml)

Zero-dependency Python toolkit for **Modbus RTU** frame generation, CRC-16/MODBUS verification, typed industrial drive/VFD register-map decoding, and offline mock slave simulation.

零依赖 Python **Modbus RTU** 工具库，支持帧构建与 CRC-16 校验、工业变频器/驱动器寄存器表类型化解码以及离线从机模拟。

## Quick Start

```bash
pip install -e .
modbus-kit read --slave 1 --addr 0x0000 --count 10
modbus-kit verify "01 03 00 00 00 0A C5 CD"
```

## Testing

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Related Projects

Part of the [Frank-amber/bsp](https://github.com/Frank-amber/bsp) open-source engineering suite.

## License

MIT License — see [LICENSE](LICENSE).
