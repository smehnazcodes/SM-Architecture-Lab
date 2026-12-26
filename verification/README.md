# Verification

[Unit and integration benches](tb/README.md) and the [independent model](reference/README.md) serve different roles. Unit tests check module behavior; transaction and end-to-end tests check integration; differential tests compare instruction retirement and faults without assuming cycle equivalence. Fix and record random seeds. Cover reset during transactions, ready stalls, suppressed programming writes, and illegal instructions with no architectural write-back.

SM-16: run the [RTL/model comparison](run_sm16_cpu.py) or see the [integration results](m3-results.md). The core testbench uses both the synthesizable RAM connection and a delayed bus to exercise request and response waits.
