# SM-Architecture-Lab

An engineering project for designing, verifying, and comparing small SystemVerilog processors. The lab separates **datapath-width scaling** from **architectural feature changes**, so results can be attributed to the variable actually changed.

| Architecture | Status |
| --- | --- |
| SM-8 | External, immutable reference. The published revision and source tree are recorded in the [baseline record](docs/architecture/sm8-baseline.md). |
| SM-16 | The [v1 architecture specification](docs/architecture/sm16-v1.md) is written for review. v1 RTL, assembler and instruction-set model implemented; integrated RTL passed differential simulation. |
| SM-32 | [Multicycle RV32I prototype](rtl/architectures/sm32/README.md) passes directed, independent ELF trace and integrated FPGA-probe checks. |
| SM-64 | [Multicycle RV64I implementation](rtl/architectures/sm64/README.md) passes directed, independent ELF trace and integrated FPGA-probe checks. |

## Repository map

| Area | Purpose |
| --- | --- |
| [rtl/common](rtl/common/README.md) | Shared width-parameterized primitives and interface components |
| [rtl/architectures](rtl/architectures/README.md) | Separate SM-8, SM-16, SM-32, and SM-64 entries |
| [verification](verification/README.md) | Unit and integration benches, independent reference models, differential checking |
| [benchmarks](benchmarks/README.md) | Workload definitions, expected outputs, and measurement windows |
| [synthesis](synthesis/README.md) | Reproducible synthesis flows and selected reports |
| [analysis](analysis/methodology.md) | Experiment design, metrics, and interpretation |
| [tools](tools/README.md) | Independent assembler and trace visualization |
| [docs](docs/roadmap.md) | Milestones, review gates, and architecture decisions |

## Start here

1. Read the [SM-16 v1 specification](docs/architecture/sm16-v1.md) and review its encoding, memory, fault, and handshake rules.
2. Use the [baseline procedure](docs/architecture/sm8-baseline.md) to reproduce the original SM-8 in a disposable checkout, never in the published project's working copy.
3. Follow the [milestone gates](docs/roadmap.md). Record tool versions and target settings before comparing results using the [experiment protocol](analysis/methodology.md).

Milestone 1 reproduced the pinned baseline and verified the shared primitives; see the [verification results](verification/m1-results.md). Milestone 2 added the [SM-16 assembler](tools/assembler/README.md) and the [independent instruction-set model](verification/reference/README.md). Milestone 3 integrated the [SM-16 v1 core](rtl/architectures/sm16/README.md) and passed the [RTL/model comparison](verification/m3-results.md). Milestone 4 completed the [controlled datapath width study and frozen SM-16 v1 profile](analysis/m4-results.md). Milestone 5a measured [opt-in SHL at fixed width](analysis/m5-shl-results.md) against the archived v1 source tree. Milestone 5b measured [opt-in CMP](analysis/m5-cmp-results.md) with SHL disabled. Milestone 5c measured [opt-in MOV](analysis/m5-mov-results.md) in both register directions. Milestone 5d measured [opt-in B-pointer addressing](analysis/m5-indirect-results.md). Milestone 5e measured the [opt-in data stack](analysis/m5-stack-results.md). Milestone 5f measured [opt-in CALL and RET](analysis/m5-call-results.md) against the frozen stack-only core. Milestones 6–7 closed the [SM-32/SM-64 feasibility studies](analysis/m6-m7-results.md). The [implementation closeout](analysis/riscv-implementation-results.md) records verified RV32I/RV64I lab cores and the remaining platform limits. Generated build outputs stay local. If the source snapshots referenced by the reports are missing after cloning, run `git fetch --tags`.
