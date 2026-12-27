# Processor demos

## Compare the processors

After cloning, open [compare.html](compare.html) to compare the architecture, estimate of maximum clock frequency (Fmax), LUT4s, and flip-flops. It runs offline. The two measurement sets below are separate; they do not share the same hardware boundary.

| Experiment | Metric | 16-bit | 32-bit | 64-bit |
| --- | --- | ---: | ---: | ---: |
| Same registered ALU at each width | Median Fmax | 78.97 MHz | 43.33 MHz | 23.17 MHz |
| Same registered ALU at each width | Mapped LUT4s | 123 | 265 | 533 |
| Same registered ALU at each width | Mapped flip-flops | 53 | 101 | 197 |
| Integrated CPU + 8 KiB RAM probe | Median Fmax | Not measured | 33.59 MHz | 25.28 MHz |
| Integrated CPU + 8 KiB RAM probe | Mapped LUT4s | Not measured | 2,329 | 4,796 |
| Integrated CPU + 8 KiB RAM probe | Mapped flip-flops | Not measured | 385 | 677 |

The [width-only experiment](../analysis/m4-results.md) changes the ALU width, not the controller or RAM. The [integrated experiment](../analysis/riscv-implementation-results.md) compares two RISC-V designs; SM-16 has no matching probe. Fmax measures estimated clock frequency, not how fast a particular program runs.

## Explore instruction traces

After cloning the repository, open `demo/index.html` in a browser. It works offline with no install or server. GitHub's file viewer does not run the explorer; the main README has a walkthrough you can read directly on GitHub.

| Scenario | What to look for |
| --- | --- |
| SM-16 · Subroutine return | `CALL` saves the address after its extension word. `RET` retrieves it, restores the stack pointer, and resumes at that address. |
| SM-32 · 7 + 5 | The executable loads two constants, adds them into `a0` (`x10`), and stops at a breakpoint. |
| SM-64 · Byte lanes | `LW` fills the high bits with the sign bit; `LWU` fills them with zeros. Byte stores write only the selected lanes (mask bit 0 is the lowest-addressed byte in the beat). |

PCs are byte addresses. Instruction rows show retirement and may represent several cycles; a RISC-V breakpoint instead records a terminal trap. The demo is a trace viewer, not an emulator or timing benchmark.

## Regenerate the captured traces

From the repository root, with Python 3.10+ and Icarus Verilog on your PATH:

1. Follow the [CALL/RET reproduction steps](../analysis/m5-call-results.md#reproduce) to obtain `build/sm16_call/single_call.log`.
2. Run the RV32 and RV64 suites, then convert the logs:

   ```sh
   python verification/run_sm32.py
   python verification/run_sm64.py
   python demo/build_traces.py
   ```

The converter reads the SM-16 log and the RV32 ELF and RV64 byte-lane logs for bus profile 0. Display mnemonics label the known fixtures; addresses, instruction words and effects come from the captured trace records.
