# Processor trace explorer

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
