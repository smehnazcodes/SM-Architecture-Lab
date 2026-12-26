# Shared RV32I/RV64I RTL

- [Integer core](rv_integer_core.sv): separate fetch, registered operand read, execute and optional memory states; one outstanding bus transaction; retirement and terminal trap events.
- [Integer execution](rv_integer_execute.sv): shared base formats and control flow, plus RV64I-only word operations and data-access forms guarded by XLEN.
- [Word RAM](rv_integer_ram.sv): native bus words, per-byte store mask, and full-width address checks.

Use XLEN 32 or 64. [SM-32](../sm32/README.md) retains its original top, external bus width and trace widths. [SM-64](../sm64/README.md) has a native 64-bit bus. Both use the registered [register-file design](../../../synthesis/probes/rv_register_file.sv). These are nonprivileged lab execution environments, not privileged platforms.
