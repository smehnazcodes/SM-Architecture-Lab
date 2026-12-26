"""Verify opt-in stack operations and measure them against frozen SM-16 v1."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, fixtures, words
from run_sm16_shl import source_hash, verify_frozen_sources
from sm16_experiment import map_cpu, simulate
from tools.assembler.sm16asm import AssemblyError, assemble


BENCHMARKS = ROOT / "benchmarks/sm16/stack"


def check_sp(output: Path, label: str, expected: int) -> None:
    log = (output / f"{label}.log").read_text(encoding="utf-8")
    values = [int(line.split()[1], 16) for line in log.splitlines() if line.startswith("T ")]
    if values != [expected]:
        raise AssertionError(f"{label}: SP {values} differs from expected 0x{expected:04X}")


def check_isa(output: Path, disabled: tuple, enabled: tuple, stalled: tuple) -> None:
    if assemble("push a\nPOP A\nHALT", enable_stack=True) != bytes.fromhex("50 00 51 00 ff 00"):
        raise AssertionError("incorrect stack encoding")
    for source, feature in (("PUSH A", False), ("POP A", False), ("PUSH B", True),
                            ("POP", True), ("PUSH A, 1", True)):
        try:
            assemble(source, enable_stack=feature)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input {source!r}")

    for name, image in fixtures().items():
        label = f"compatible_{name}"
        simulate(label, image, output, enabled, enable_stack=True)
        check_sp(output, label, 0x4000)

    illegal = [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]
    for header, simulator, stack in (
        (0x50, disabled, False), (0x51, disabled, False), (0x0150, enabled, True), (0x0151, enabled, True),
    ):
        events, _, _, _ = simulate(f"illegal_{header:04x}", words(header), output, simulator, enable_stack=stack)
        if events != illegal:
            raise AssertionError(f"0x{header:04X}: expected illegal-header fault")

    # One extra pop on the empty stack must fault without even a data request.
    for label, simulator in (("underflow_direct", enabled), ("underflow_stalled", stalled)):
        events, writes, state, (_, reads, write_requests) = simulate(
            label, words(0x51), output, simulator, enable_stack=True,
        )
        fault = {"kind": "fault", "pc": 0, "cause": "stack_underflow", "bad_address": 0x4000}
        if events != [fault] or writes or (reads, write_requests) != (1, 0) or state[:4] != (0, 0, 0, 0):
            raise AssertionError(f"{label}: imprecise underflow")
        check_sp(output, label, 0x4000)

    # SUB on the reset registers sets Z and C. Loads and stack operations preserve them.
    values = [(0xBEEF + 7919 * index) & 0xFFFF for index in range(128)]
    program = [0x21, 0x11, 0x8001]
    for value in values:
        program.extend((0x10, value, 0x50))
    for label, simulator in (("lifo_direct", enabled), ("lifo_stalled", stalled)):
        image = words(*program, *([0x51] * 128), 0xFF)
        events, writes, state, (_, _, write_requests) = simulate(label, image, output, simulator, enable_stack=True)
        pushes = [event for event in events if event.get("header") == 0x50]
        pops = [event for event in events if event.get("header") == 0x51]
        descending = list(range(0x3FFE, 0x3EFE, -2))
        ascending = list(range(0x3F02, 0x4002, 2))
        if ([(event["sp_write"], event["memory_data"]) for event in pushes] != list(zip(descending, values))
                or [(event["sp_write"], event["a_write"]) for event in pops] != list(zip(ascending, reversed(values)))
                or writes != list(zip(descending, values)) or write_requests != 128
                or state[:4] != (values[0], 0x8001, 1, 1) or not state[-2]):
            raise AssertionError(f"{label}: wrong LIFO order, SP, or flags")
        for event in pushes + pops:
            if event["extension"] is not None or event["next_pc"] != event["pc"] + 2:
                raise AssertionError(f"{label}: stack operations must retire a single word")
        check_sp(output, label, 0x4000)

    overflow = words(*program, 0x50, 0xFF)
    fault_pc = len(words(*program))
    events, writes, state, (_, reads, write_requests) = simulate(
        "overflow", overflow, output, stalled, enable_stack=True,
    )
    fault = {"kind": "fault", "pc": fault_pc, "cause": "stack_overflow", "bad_address": 0x3EFE}
    if (events[-1] != fault or len(writes) != 128 or write_requests != 128
            or reads != len(program) + 1 or state[:4] != (values[-1], 0x8001, 1, 1)):
        raise AssertionError("overflow issued a data request or changed architectural state")
    check_sp(output, "overflow", 0x3F00)

    image = assemble((BENCHMARKS / "single_stack.asm").read_text(encoding="utf-8"), enable_stack=True)
    _, writes, state, _ = simulate("stack_reset", image, output, stalled, plusargs=("+reset_probe",),
                                    enable_stack=True)
    if writes != [(0x3FFE, 0xBEEF)] or state[:4] != (0xBEEF, 0, 0, 0):
        raise AssertionError("stack state is not restartable after canceled transactions")
    check_sp(output, "stack_reset", 0x4000)


def workloads(output: Path, baseline: tuple, candidate: tuple) -> list[dict]:
    rows = []
    for pair in ("single", "nested"):
        outcomes = []
        for mode, simulator, stack in (("v1", baseline, False), ("stack", candidate, True)):
            label = f"{pair}_{mode}"
            image = assemble((BENCHMARKS / f"{label}.asm").read_text(encoding="utf-8"), enable_stack=stack)
            events, stored, state, (cycles, reads, writes) = simulate(
                label, image, output, simulator, enable_stack=stack,
            )
            expected_reads = sum(1 + (event["extension"] is not None) +
                                 (event["header"] in (0x40, 0x51)) for event in events)
            if not state[-2] or writes != len(stored) or reads != expected_reads:
                raise AssertionError(f"{label}: wrong terminal status or bus counts")
            if stack:
                check_sp(output, label, 0x4000)
            outcomes.append((state[:4], stored))
            rows.append({
                "workload": pair, "configuration": mode, "image_sha256": hashlib.sha256(image).hexdigest(),
                "cycles": cycles, "bytes": len(image), "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]), "final_sp": 0x4000 if stack else None,
                "accepted_data_writes": stored,
            })
            print(f"{pair}/{mode}: {cycles} cycles, {len(events)} retired, {reads} reads, "
                  f"{writes} writes, {len(image)} bytes", flush=True)
        if outcomes[0] != outcomes[1]:
            raise AssertionError(f"{pair}: final state or accepted data writes differ")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="export of the sm16-v1-sources Git tree")
    baseline = parser.parse_args().baseline.resolve()
    pinned = verify_frozen_sources(baseline)
    output = ROOT / "build/sm16_stack"
    output.mkdir(parents=True, exist_ok=True)
    original = output / "frozen"
    original.mkdir(exist_ok=True)
    base_sim = compile_bench(original, False, enable_shl=None, source_root=baseline)
    off_sim = compile_bench(output, False)
    on_sim = compile_bench(output, False, enable_stack=True)
    stalled_sim = compile_bench(output, True, enable_stack=True)
    check_isa(output, off_sim, on_sim, stalled_sim)
    print("PASS: stack encoding, v1 compatibility, 128-word LIFO, overflow/underflow, stalls, and reset", flush=True)
    profiles = workloads(output, base_sim, on_sim)

    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for mapped resource counts.")
    inputs = set(pinned) | {
        "verification/run_sm16_stack.py", "verification/run_sm16_shl.py", "verification/sm16_experiment.py",
    }
    hashes = {name: source_hash(ROOT / name) for name in sorted(inputs)}
    report = {
        "frozen_lock_sha256": source_hash(ROOT / "analysis/sm16-v1-lock.json"),
        "candidate_changed_source_sha256": {name: digest for name, digest in hashes.items() if pinned.get(name) != digest},
        "profiles": profiles,
        "resources": {
            "flow": subprocess.check_output([yosys, "-V"], text=True).strip() + "; synth_ice40 -top sm16_cpu",
            "scope": "16-bit CPU top (external RAM excluded), mapped cells; no physical timing",
            "frozen_v1": map_cpu(yosys, output, "v1", baseline, {}),
            "stack_only": map_cpu(yosys, output, "stack", ROOT, {
                "ENABLE_STACK": True, "ENABLE_INDIRECT": False, "ENABLE_MOV": False,
                "ENABLE_SHL": False, "ENABLE_CMP": False,
            }),
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()

