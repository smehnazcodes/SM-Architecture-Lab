"""Verify opt-in register MOV and compare it with the frozen SM-16 v1 CPU."""

import argparse
import hashlib
import json
import random
import shutil
import subprocess
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, fixtures, words
from run_sm16_shl import source_hash, verify_frozen_sources
from sm16_experiment import map_cpu, simulate
from tools.assembler.sm16asm import AssemblyError, assemble


def check_isa(output: Path, disabled: tuple, enabled: tuple, stalled: tuple, combined: tuple) -> None:
    if assemble("mov a, b\nMOV B,A", enable_mov=True) != bytes.fromhex("14 00 15 00"):
        raise AssertionError("incorrect MOV header bytes")
    for source, flag in (("MOV A, B", False), ("MOV B,A", False), ("MOV A, A", True),
                         ("MOV B", True), ("MOV A, 1", True), ("MOV A, B, A", True)):
        try:
            assemble(source, enable_mov=flag)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input {source!r} at enabled={flag}")

    for name, image in fixtures().items():
        simulate(f"compatible_{name}", image, output, enabled, enable_mov=True)

    expected_fault = [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]
    for header, simulator, enable_mov in (
        (0x0014, disabled, False), (0x0015, disabled, False),
        (0x0114, enabled, True), (0x0115, enabled, True), (0x0025, enabled, True), (0x0026, enabled, True),
    ):
        events, _, _, _ = simulate(f"illegal_{header:04x}", words(header), output, simulator,
                                  enable_mov=enable_mov)
        if events != expected_fault:
            raise AssertionError(f"{header:04X}: expected illegal-header fault")

    rng = random.Random(37849)
    inputs = [(0, 0xFFFF), (0x8000, 1), (0xFF00, 0x00FF), (0xBEEF, 0), (0x1234, 0x1234)]
    inputs.extend((rng.randrange(0x10000), rng.randrange(0x10000)) for _ in range(64))
    # SUB at reset sets Z and C. LDI and both moves must preserve them.
    program = [0x21]
    for a, b in inputs:
        program.extend((0x10, a, 0x11, b, 0x14, 0x10, a, 0x15))
    program.append(0xFF)
    for name, simulator in (("direct", enabled), ("stalled", stalled)):
        events, writes, state, _ = simulate(f"moves_{name}", words(*program), output, simulator, enable_mov=True)
        moves = [event for event in events if event["header"] in (0x14, 0x15)]
        expected_moves = [(b, None) if to_a else (None, a) for a, b in inputs for to_a in (True, False)]
        for (a_write, b_write), event in zip(expected_moves, moves, strict=True):
            if (
                (event["a_write"], event["b_write"]) != (a_write, b_write)
                or event["z_write"] is not None or event["c_write"] is not None
                or event["extension"] is not None or event["next_pc"] != event["pc"] + 2
            ):
                raise AssertionError(f"{name}: wrong MOV retirement record: {event}")
        if writes or state[:4] != (inputs[-1][0], inputs[-1][0], 1, 1):
            raise AssertionError("MOV corrupted flags, operands, or memory")

    all_enabled = assemble("""
        LDI A, 0x8001
        SHL A
        MOV B, A
        CMP
        JZ done
        LDI A, 0xDEAD
        done: HALT
    """, enable_mov=True, enable_cmp=True, enable_shl=True)
    _, _, state, _ = simulate("all_features", all_enabled, output, combined,
                              enable_mov=True, enable_cmp=True, enable_shl=True)
    if state[:4] != (2, 2, 1, 1):
        raise AssertionError("MOV, SHL and CMP did not coexist correctly")


def workloads(output: Path, baseline: tuple, candidate: tuple) -> list[dict]:
    rows = []
    for pair in ("result_to_b", "operand_to_a"):
        outcomes = []
        for mode, simulator, mov in (("v1", baseline, False), ("mov", candidate, True)):
            path = ROOT / f"benchmarks/sm16/mov/{pair}_{mode}.asm"
            image = assemble(path.read_text(encoding="utf-8"), enable_mov=mov)
            events, accepted_writes, state, (cycles, reads, writes) = simulate(
                f"{pair}_{mode}", image, output, simulator, enable_mov=mov,
            )
            expected_reads = sum(1 + (event["extension"] is not None) for event in events)
            if not state[-2] or writes or accepted_writes or reads != expected_reads:
                raise AssertionError(f"{pair}_{mode}: wrong terminal status or bus counts")
            outcomes.append(state[:4])
            rows.append({
                "workload": pair, "configuration": mode, "image_sha256": hashlib.sha256(image).hexdigest(),
                "cycles": cycles, "bytes": len(image), "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]),
            })
            print(f"{pair}/{mode}: {cycles} cycles, {len(events)} retired, {reads} reads, {len(image)} bytes",
                  flush=True)
        if outcomes[0] != outcomes[1]:
            raise AssertionError(f"{pair}: final A/B/Z/C differ")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="export of the sm16-v1-sources Git tree")
    baseline = parser.parse_args().baseline.resolve()
    pinned = verify_frozen_sources(baseline)
    output = ROOT / "build/sm16_mov"
    output.mkdir(parents=True, exist_ok=True)
    original = output / "frozen"
    original.mkdir(exist_ok=True)
    base_sim = compile_bench(original, False, enable_shl=None, source_root=baseline)
    off_sim = compile_bench(output, False)
    on_sim = compile_bench(output, False, enable_mov=True)
    stalled_sim = compile_bench(output, True, enable_mov=True)
    combined_sim = compile_bench(output, False, enable_mov=True, enable_cmp=True, enable_shl=True)
    check_isa(output, off_sim, on_sim, stalled_sim, combined_sim)
    print("PASS: MOV golden bytes, compatibility, preserved flags, both directions, and stalls", flush=True)
    profiles = workloads(output, base_sim, on_sim)

    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for mapped resource counts.")
    inputs = set(pinned) | {
        "verification/run_sm16_mov.py", "verification/run_sm16_shl.py", "verification/sm16_experiment.py",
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
            "mov_only": map_cpu(yosys, output, "mov", ROOT, {"ENABLE_MOV": True, "ENABLE_SHL": False, "ENABLE_CMP": False}),
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()
