"""Verify opt-in B-pointer data accesses and measure them against frozen v1."""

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


BENCHMARKS = ROOT / "benchmarks/sm16/indirect"


def check_isa(output: Path, disabled: tuple, enabled: tuple, stalled: tuple, with_mov: tuple) -> None:
    if assemble("lda [ b ]\nSTA [B]\nLDA 0x0100", enable_indirect=True) != bytes.fromhex("42 00 43 00 40 00 00 01"):
        raise AssertionError("incorrect indirect or absolute encoding")
    for source, feature in (("LDA [B]", False), ("STA [B]", False), ("LDA [A]", True),
                            ("STA [B+2]", True), ("JMP [B]", True)):
        try:
            assemble(source, enable_indirect=feature)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input {source!r}")

    for name, image in fixtures().items():
        simulate(f"compatible_{name}", image, output, enabled, enable_indirect=True)

    illegal = [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]
    for header, simulator, indirect in (
        (0x42, disabled, False), (0x43, disabled, False), (0x0142, enabled, True), (0x0143, enabled, True),
    ):
        events, _, _, _ = simulate(f"illegal_{header:04x}", words(header), output, simulator,
                                    enable_indirect=indirect)
        if events != illegal:
            raise AssertionError(f"0x{header:04X}: expected illegal-header fault")

    rng = random.Random(37849)
    pointers = [0x0800, 0x3FFE] + rng.sample(range(0x1000, 0x3FFE, 2), 32)
    data = [(pointer, rng.randrange(0x10000)) for pointer in pointers]
    program = [0x21]  # With A=B=0, SUB sets both flags.
    for pointer, value in data:
        program.extend((0x11, pointer, 0x10, value, 0x43, 0x10, 0, 0x42))
    program.append(0xFF)
    for label, simulator in (("direct", enabled), ("stalled", stalled)):
        events, writes, state, _ = simulate(f"pointers_{label}", words(*program), output, simulator,
                                            enable_indirect=True)
        transfers = [event for event in events if event.get("header") in (0x42, 0x43)]
        if not state[-2] or writes != data or state[:4] != (data[-1][1], data[-1][0], 1, 1):
            raise AssertionError(f"{label}: pointer access changed flags, B, or stored the wrong value")
        for event in transfers:
            if event["extension"] is not None or event["next_pc"] != event["pc"] + 2:
                raise AssertionError(f"{label}: an indirect access consumed an extension")

    for opcode in (0x42, 0x43):
        for pointer, cause in ((0x0101, "misaligned_access"), (0x4000, "unmapped_access"),
                               (0xFFFF, "misaligned_access")):
            image = words(0x10, 0xBEEF, 0x11, pointer, opcode, 0xFF)
            events, writes, state, _ = simulate(f"fault_{opcode:02x}_{pointer:04x}", image, output, stalled,
                                                enable_indirect=True)
            if (events[-1] != {"kind": "fault", "pc": 8, "cause": cause, "bad_address": pointer}
                    or writes or state[:2] != (0xBEEF, pointer)):
                raise AssertionError(f"0x{opcode:02X} at 0x{pointer:04X}: imprecise pointer fault")

    dynamic = assemble("""
        LDI A, 0x3F00
        LDI B, 0xFE
        ADD
        MOV B, A
        LDI A, 0xBEEF
        STA [B]
        LDI A, 0
        LDA [B]
        HALT
    """, enable_mov=True, enable_indirect=True)
    _, writes, state, _ = simulate("computed_pointer_reset", dynamic, output, with_mov,
                                    plusargs=("+reset_probe",), enable_indirect=True, enable_mov=True)
    if writes != [(0x3FFE, 0xBEEF)] or state[:4] != (0xBEEF, 0x3FFE, 0, 0):
        raise AssertionError("calculated B pointer did not reach the last RAM word")


def workloads(output: Path, baseline: tuple, candidate: tuple) -> list[dict]:
    rows = []
    for pair in ("round_trip", "reused_pointer"):
        outcomes = []
        for mode, simulator, indirect in (("v1", baseline, False), ("indirect", candidate, True)):
            image = assemble((BENCHMARKS / f"{pair}_{mode}.asm").read_text(encoding="utf-8"),
                             enable_indirect=indirect)
            events, stored, state, (cycles, reads, writes) = simulate(
                f"{pair}_{mode}", image, output, simulator, enable_indirect=indirect,
            )
            expected_reads = sum(1 + (event["extension"] is not None) +
                                 (event["header"] in (0x40, 0x42)) for event in events)
            if not state[-2] or writes != len(stored) or reads != expected_reads:
                raise AssertionError(f"{pair}_{mode}: wrong terminal status or bus counts")
            outcomes.append((state[:4], stored))
            rows.append({
                "workload": pair, "configuration": mode, "image_sha256": hashlib.sha256(image).hexdigest(),
                "cycles": cycles, "bytes": len(image), "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]), "accepted_data_writes": stored,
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
    output = ROOT / "build/sm16_indirect"
    output.mkdir(parents=True, exist_ok=True)
    original = output / "frozen"
    original.mkdir(exist_ok=True)
    base_sim = compile_bench(original, False, enable_shl=None, source_root=baseline)
    off_sim = compile_bench(output, False)
    on_sim = compile_bench(output, False, enable_indirect=True)
    stalled_sim = compile_bench(output, True, enable_indirect=True)
    with_mov = compile_bench(output, True, enable_indirect=True, enable_mov=True)
    check_isa(output, off_sim, on_sim, stalled_sim, with_mov)
    print("PASS: pointer goldens, v1 compatibility, precise faults, stalls, and reset", flush=True)
    profiles = workloads(output, base_sim, on_sim)

    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for mapped resource counts.")
    inputs = set(pinned) | {
        "verification/run_sm16_indirect.py", "verification/run_sm16_shl.py", "verification/sm16_experiment.py",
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
            "indirect_only": map_cpu(yosys, output, "indirect", ROOT, {
                "ENABLE_INDIRECT": True, "ENABLE_MOV": False, "ENABLE_SHL": False, "ENABLE_CMP": False,
            }),
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()

