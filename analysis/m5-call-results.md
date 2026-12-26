# Milestone 5f: fixed-width subroutine experiment

[CALL and RET](../docs/architecture/sm16-call.md) were compared with the exact **stack-only** core, not a width change or a v1 core without a stack. The reference is the local `sm16-stack-sources` tree, pinned by the [stack input lock](sm16-stack-lock.json). Both CPU configurations are 16-bit, use direct synchronous RAM, and have SHL, CMP, MOV and indirect addressing disabled. The [machine-readable results](sm16-call-study.json) record source and image identity, terminal state, transfers and mapped resources.

| Workload | Cycles, stack-only → CALL/RET | Retired | Code bytes | Reads / writes |
| --- | ---: | ---: | ---: | ---: |
| [Single subroutine](../benchmarks/sm16/call/single_call.asm) | 40 → 24 | 7 → 4 | 22 → 12 | 12/1 → 7/1 |
| [Nested subroutines](../benchmarks/sm16/call/nested_call.asm) | 70 → 38 | 12 → 6 | 38 → 18 | 21/2 → 11/2 |

The stack-only fixtures use a hardcoded return literal, PUSH/JMP, and POP/JMP. They perform the same number of stack reads and writes, but execute more instructions and fetch more words. Both variants agree on final A/B/Z/C, restore SP to 0x4000, and write the same stack slots. Saved return values differ between layouts and are checked against each program's actual instruction addresses. These are static-call fixtures, not a claim that fixed JMP targets implement a general return instruction.

On the CPU-only boundary with external RAM excluded, Yosys `synth_ice40` mapped **561 → 621 LUT4s**, **291 → 292 FFs**, and **39 → 39 carry cells**. These are whole-CPU mapping counts for this experiment, not routed timing.

Tests checked normal and nested returns above 0x00FF, stack overflow after 128 nested calls, empty returns, bad CALL and RET targets, a missing CALL extension, target-validation precedence on a full stack, and stalls/reset during pending transfers. The feature-off CPU passed 29 RTL/model scenarios; 17 software tests passed.

## Reproduce

From the lab root, with the OSS CAD tools on PATH:

```powershell
New-Item -ItemType Directory -Force build
git archive --format=zip --output=build/sm16-stack-sources.zip sm16-stack-sources
Expand-Archive -LiteralPath build/sm16-stack-sources.zip -DestinationPath build/sm16-stack-sources
python verification/run_sm16_call.py --baseline build/sm16-stack-sources
```

The runner checks the stack-only hashes before compiling the reference. Logs and a new summary are written below ignored build output.
