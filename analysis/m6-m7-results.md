# SM-32 and SM-64 feasibility closeout

[SM-32](../docs/architecture/sm32-feasibility.md) selects a multicycle RV32I base with registered operand reads. [SM-64](../docs/architecture/sm64-feasibility.md) selects RV64I after RV32I is verified. The custom accumulator remains a separate width-scaling control, not a RISC-V compatibility claim.

## Measured register-file cost

The isolated [32-entry, two-read/one-write probe](../synthesis/probes/rv_register_file.sv) holds x0 behavior and the port count constant. The [simulation](../synthesis/probes/rv_register_file_tb.sv) checks all writable indices, x0 on both ports, simultaneous reads, read latency and overwriting without corrupting another register. Same-address concurrent read/write is outside the probe; the multicycle schedule separates operand reads and write-back.

| XLEN | Read style | iCE40 LUT4s | FFs | Inferred 4-Kibit BRAMs | Simulation |
| ---: | --- | ---: | ---: | ---: | --- |
| 32 | Asynchronous | 1,841 | 992 | 0 | Pass |
| 32 | Registered | 83 | 74 | 4 | Pass |
| 64 | Asynchronous | 3,886 | 1,984 | 0 | Pass |
| 64 | Registered | 147 | 138 | 8 | Pass |

Registered reads trade a read edge for much lower mapped logic use. These counts are not routed timing, whole-core utilization, or fit. The earlier HX8K tool report lists 32 RAM blocks; a 16 KiB data RAM alone needs all 32 even at ideal packing. Budget a smaller FPGA RAM aperture or larger target and measure integrated fit, including register-file replication, byte lanes and instruction/data RAM. The [earlier ripple datapath timing study](m4-results.md) is a separate comparison and does not predict RV32I/RV64I clock speeds.

## Tooling and completion

Icarus and Yosys ran all four configurations. No RISC-V GCC/LLVM toolchain or Sail/Spike/QEMU executable was found on PATH or in the checked local tool directories. Pin and integrate the external ELF and reference tooling at the execution milestone; no ISA execution or certification is claimed.

The documented roadmap through M7 is complete at its stated scope. SM-16 v1 and the optional extensions remain functional lab implementations; SM-32 and SM-64 are architecture decisions, not implemented processors. No repository was published.

Reproduce from the lab root:

```powershell
python synthesis/scripts/run_rv_regfile_probe.py
```

The [JSON report](../synthesis/reports/rv-regfile-probe.json) records tool versions, source digests and results. The runner writes logs under ignored build output. See the [Windows simulator notes](../verification/m1-results.md) for helper paths.
