# Contributing to modbus-rtu-kit

Contributions, bug reports, device register-map templates, and feature requests are welcome!

## Guidelines

1. Keep the core package **zero-dependency** (Python 3.9+ standard library only).
2. Add unit tests under `tests/` for all new functions, protocol edge cases, or bug fixes.
3. Run the full test suite before submitting a Pull Request:
   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -v
   ```
4. Follow clear commit messages (e.g. `feat:`, `fix:`, `docs:`, `test:`).
