# Milestone 5a: fixed-width SHL experiment

The [opt-in SHL feature](../docs/architecture/sm16-shl.md) holds the datapath at 16 bits and leaves the memory, fetch, and controller schedule unchanged. The reference is the exact SM-16 v1 input tree, preserved locally as `sm16-v1-sources` (Git tree `7a1c5321c477f2512b89ba6e8fc89a0d9f534d0d`). The [v1 input lock](sm16-v1-lock.json) still verifies the exported baseline. The [machine-readable report](sm16-shl-study.json) records the inputs and exact outputs.

## Paired workloads

Both versions start from reset and agree on final A, B, Z and C, with no data writes. The measurement window is after start acceptance through HALT retirement, after program loading. The direct synchronous RAM is used in both runs.

| Pair | Frozen v1 cycles → SHL cycles | Retired | Code bytes | Bus reads |
| --- | ---: | ---: | ---: | ---: |
| [B required to end at 0x1234](../benchmarks/sm16/shl/live_b_v1.asm) | 26 → 20 | 5 → 4 | 16 → 12 | 8 → 6 |
| [Control: B already equals A](../benchmarks/sm16/shl/equal_b_v1.asm) | 20 → 20 | 4 → 4 | 12 → 12 | 6 → 6 |

The first pair uses a known-input v1 sequence: place a duplicate of the input in B for ADD, then set the required final B. SHL avoids that temporary operand and saves six cycles (about 23%) in this fixture. This is not a claim that every doubling operation speeds up: the second pair needs no workaround in v1 and sees no cycle benefit. For arbitrary A when B must stay intact, SHL also directly expresses a register operation that the v1 ADD cannot perform by itself.

## Resource cost and verification

Yosys `synth_ice40`, with the same 16-bit [CPU top](../rtl/architectures/sm16/sm16_cpu.sv) boundary and external RAM excluded, mapped **461 → 467 LUT4s**, **255 → 256 FFs**, and **13 → 13 carry cells**. These are mapped resource counts, not routed timing or a board measurement.

Tested 70 shift inputs (six boundary values plus 64 seeded random values) on both direct and delayed buses. The comparison checked carry-out, full-width zero, preservation of B, one-word retirement, stored-Z branch behavior, disabled-mode illegal-opcode behavior, and rejection of reserved header bits. All existing differential fixtures also ran with SHL enabled; the default v1 regression still passed 29 scenarios and the tools passed 17 tests.

## Reproduce

From the lab root with the OSS CAD Suite tools and Python on PATH, use a fresh ignored export directory:

```powershell
New-Item -ItemType Directory -Force build
git archive --format=zip --output=build/sm16-v1-sources.zip sm16-v1-sources
git archive --format=zip --output=build/sm16-shl-sources.zip sm16-shl-sources
Expand-Archive -LiteralPath build/sm16-v1-sources.zip -DestinationPath build/sm16-v1-sources
Expand-Archive -LiteralPath build/sm16-shl-sources.zip -DestinationPath build/sm16-shl-sources
python build/sm16-shl-sources/verification/run_sm16_shl.py --baseline build/sm16-v1-sources
```

The candidate snapshot is local Git tree 34ad6ae0e196b2c92c56d7489cc11883fb28a99d. The runner refuses a baseline whose inputs differ from the lock, then uses the frozen CPU for the v1 counts. It writes logs and a new summary below ignored build output. See [Milestone 1](../verification/m1-results.md) for Icarus path settings on the tested Windows toolchain.
