# Milestone 3: SM-16 v1 integration

The integrated SystemVerilog core was compared against the Python instruction-set model. All **29 scenarios** passed: fourteen fixtures using the direct CPU/RAM top, the same fixtures using a stalled CPU bus, and an additional delayed-response reset scenario.

The comparison checks retirement and fault records field by field, the final A/B/Z/C/PC and terminal state, and accepted RAM writes independently of the retire trace. The testbench also checks request stability while stalled, single outstanding ownership, programming priority at start, rejection of programming during execution, reset during a pending fetch, persistence of a committed store across reset, and no new activity after HALT or fault.

Fixtures cover all 14 operations; 96 seeded arithmetic operations; reads and writes at high addresses; writable code; taken and untaken branches; illegal and reserved headers; odd and unmapped addresses; and header/extension fetch faults at the RAM boundary. The memory round-trip writes and reloads 0xBEEF at 0x3FFE. The 17 assembler/model tests also passed.

## Reproduce

From the lab root with Python, Icarus Verilog and vvp on PATH:

```powershell
python verification/run_sm16_cpu.py
python -m unittest discover -s verification -p "test_sm16.py"
```

This run used Python 3.13.15, Icarus Verilog/vvp 14.0 devel, and Yosys 0.72+30 (`dd2fec0f2`). See the [Windows tool notes](m1-results.md) if the simulator needs explicit helper/module paths. The runner writes per-scenario logs and compiled images to ignored build output.

A Yosys hierarchy, process-lowering, memory-collection, and structural check also passed on the integrated top:

```powershell
$rtlFiles = Get-ChildItem -LiteralPath rtl/common,rtl/common/cells,rtl/architectures/sm16 -Filter '*.sv' |
    ForEach-Object { '"' + $_.FullName.Replace('\', '/') + '"' }
$script = 'read_verilog -sv ' + ($rtlFiles -join ' ') + '; hierarchy -check -top sm16_system; proc; opt; memory_collect; check -assert'
yosys -Q -T -q -p $script
```

These are functional simulation and structural results, not a timing or area measurement, formal proof, or a synthesized SM-16 netlist simulation.
