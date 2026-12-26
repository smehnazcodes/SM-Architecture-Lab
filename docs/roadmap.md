# Milestones and review gates

| Gate | Deliverable | Evidence needed before moving on |
| --- | --- | --- |
| M0 — Foundation | Separate local repository, immutable SM-8 pin, SM-16 v1 specification, and two-track methodology | Review encoding, memory alignment/map, handshake, fault rules, and the intended comparison baseline. No new core RTL. |
| M1 — Baseline and shared primitives | Reproduce the pinned SM-8 run. Bring up width-parameterized register, mux, add/subtract, adder and ALU in isolation | Record tool versions and logs. Exhaustive small/8-bit checks; directed and seeded randomized 16-bit checks for carry, borrow, full-width zero and reset. Add 32/64 elaboration or unit checks without implementing those processors. |
| M2 — ISA contract in tools | Build a standalone assembler and separately implemented functional model | Golden bytes, label fixups over 0x00FF, malformed and oversized input, instruction semantics, branch and memory fault cases; review observable retirement effects. |
| M3 — SM-16 v1 integration | Connect datapath, PC/fetch, memory interface and multicycle controller | Check all 14 operations, high bytes/addresses, alignment/bounds, branches taken/not taken, masked loader writes, reset in flight, and exactly-once stores under stalls. Compare retired instructions and fault events to the independent model. |
| M4 — Measurement | Freeze v1 reference; run controlled width-only experiments and characterize SM-16 v1 | Fixed target configuration, recorded workload and seeds, documented timing window, replayable build and measurement commands. Report no area or delay claims without evidence. |
| M5 — SM-16 extensions | One change at a time: register move/compare and shifts, indirect addressing, then stack and CALL/RET | Each change gets an encoding/flag or stack contract, focused tests, and a fixed-width before/after experiment. Combined features are a separate experiment. |
| M6 — SM-32 feasibility | Compare a compatible core direction with a small RV32I candidate | Review register file, encodings, branch model, address alignment, execution environment, toolchain, compliance testing, and target cost. A decision, not an implementation commitment. |
| M7 — SM-64 feasibility | Compare a compatible core direction with an RV64I candidate | Review XLEN effects, narrower operations and sign extension, load/store lanes, implementable memory map, timing and verification impact. A decision, not an implementation commitment. |

## Roadmap closeout

M0–M5 delivered the foundation, functional SM-16 v1, controlled width study and independently measured SM-16 extensions through [CALL/RET](../analysis/m5-call-results.md). M6 and M7 are complete as [feasibility decisions](../analysis/m6-m7-results.md), not implemented cores. The selected implementation order is multicycle RV32I, followed by RV64I after verification.

## SM-32 implementation phase

M8 has a working [RV32I prototype and directed verification](../analysis/m8-sm32-bringup.md). The subsequent [RISC-V closeout](../analysis/riscv-implementation-results.md) adds independent compiler-linked retirement checks and FPGA routing probes for both widths. Architectural certification and board validation are outside the demonstrated scope.

## Working practices

Keep the original repository outside this lab as a read-only reference; use a disposable pinned checkout for executable regressions. Keep work in focused local commits, preferably one reviewable design or experiment per commit. Keep source, test vectors, experiment manifests, and curated result summaries in version control; leave waveforms, generated netlists, and scratch output ignored. Do not commit an experiment result without its exact source revisions, inputs, and reproducer. Do not publish or add a remote as part of the local workflow.

At each gate, review the engineering rationale and evidence together before taking on the next milestone. Distinguish planned, implemented, verified, and measured work in every summary.
