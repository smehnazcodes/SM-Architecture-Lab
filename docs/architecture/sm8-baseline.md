# SM-8 baseline

- Upstream: [smehnazcodes/SM-8-Computer](https://github.com/smehnazcodes/SM-8-Computer)
- Pinned commit: [d9c06da83946b6bf8cea7fabf8a283a55534df00](https://github.com/smehnazcodes/SM-8-Computer/commit/d9c06da83946b6bf8cea7fabf8a283a55534df00)
- Git tree: `e474538b51a869a621da7e33498c394521497b00`
- Provenance: GitHub's main ref, the original checkout's HEAD, and its local origin/main agreed when pinned. The original checkout was clean in the read-only inspection. The pin is immutable even if main advances.
- Validation status: Milestone 1 reproduced the countdown in RTL and a generic Yosys netlist, and ran the original exhaustive ALU bench. See [verification results](../../verification/m1-results.md).

## Original design to preserve

The [SM-8 RTL at the pin](https://github.com/smehnazcodes/SM-8-Computer/tree/d9c06da83946b6bf8cea7fabf8a283a55534df00/hdl/rtl) has two 8-bit registers, a NAND-derived datapath and ripple adder, two stored flags, an 8-bit PC, and 256 bytes of single-port synchronous shared RAM. Fetch advances one byte at a time. The same fetch register holds opcode, immediate, and address bytes, so the controller retains the operand intent when it fetches the next byte. SM-16 retains the programming model but separates those roles.

Reuse the one-bit gates, mux, flip-flop and adders unchanged where appropriate. The register, ripple chain, add/subtract unit and ALU logic can be generalized; the ALU's four-pair zero tree must become width-independent. Address stepping, fetch, decode, arbitration, and program-image serialization need architectural decisions, not just larger vectors.

## Reproduce in isolation

From the lab root, in a terminal with Git, Python and the OSS CAD tools available:

```powershell
git clone https://github.com/smehnazcodes/SM-8-Computer.git baselines/sm8
git -C baselines/sm8 switch --detach d9c06da83946b6bf8cea7fabf8a283a55534df00
git -C baselines/sm8 rev-parse HEAD 'HEAD^{tree}'
python baselines/sm8/hdl/tools/run_sm8.py baselines/sm8/hdl/programs/countdown.asm --check-netlist
```

Compare both Git values with this record before running results. The upstream README expects the countdown to halt after 61 cycles with A=00, B=01, Z=1, C=1. The upstream runner writes only into the disposable checkout's build directory. Record tool versions and outputs in the lab when this is actually run. Do not compare unmodified SM-8 with SM-16 v1 and label the difference width-only: their fetch and memory systems differ.
