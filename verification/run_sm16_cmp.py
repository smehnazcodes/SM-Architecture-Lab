"""Verify opt-in CMP and compare its fixed-width implementation to frozen v1."""

import argparse
import hashlib
import json
import random
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, expected, fixtures, parse_trace, words, write_loader_words
from run_sm16_shl import source_hash, verify_frozen_sources
from tools.assembler.sm16asm import AssemblyError, assemble


def simulate(
    label: str, image: bytes, output: Path, simulator: tuple[str, Path],
    *, cmp: bool = False, shl: bool = False,
) -> tuple:
    image_path = output / f"{label}.hex"
    write_loader_words(image_path, image)
    result = subprocess.run([*simulator, f"+words={image_path.as_posix()}"],
                            cwd=ROOT, capture_output=True, text=True)
    (output / f"{label}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"{label}: simulation failed\n{result.stdout}{result.stderr}")
    observed = parse_trace(result.stdout)
    oracle = expected(image, enable_cmp=cmp, enable_shl=shl)
    if observed != oracle:
        for index, (rtl, reference) in enumerate(zip(observed[0], oracle[0])):
            if rtl != reference:
                raise AssertionError(f"{label}: event {index}: RTL {rtl}; model {reference}")
        raise AssertionError(f"{label}: event count, bus stores, or terminal state differs")
    samples = [line.split()[1:] for line in result.stdout.splitlines() if line.startswith("M ")]
    if len(samples) != 1:
        raise AssertionError(f"{label}: expected one measurement record")
    return (*observed, tuple(map(int, samples[0])))


def check_isa(output: Path, disabled: tuple, enabled: tuple, stalled: tuple, combined: tuple) -> None:
    if assemble("cmp", enable_cmp=True) != bytes.fromhex("26 00"):
        raise AssertionError("incorrect CMP header")
    for source, option in (("CMP", False), ("CMP A, B", True), ("CMP 1", True)):
        try:
            assemble(source, enable_cmp=option)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input {source!r} at enabled={option}")

    for name, image in fixtures().items():
        simulate(f"compatible_{name}", image, output, enabled, cmp=True)

    illegal = [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]
    for name, header, simulator, cmp in (
        ("cmp_disabled", 0x0026, disabled, False),
        ("cmp_reserved_high_byte", 0x0126, enabled, True),
        ("shl_not_implicitly_enabled", 0x0025, enabled, True),
    ):
        events, _, _, _ = simulate(name, words(header), output, simulator, cmp=cmp)
        if events != illegal:
            raise AssertionError(f"{name}: expected an illegal-header fault")

    inputs = [(0, 0), (0, 1), (1, 0), (0x7FFF, 0x8000), (0x8000, 0x7FFF), (0xFFFF, 0xFFFF)]
    rng = random.Random(37849)
    inputs.extend((rng.randrange(0x10000), rng.randrange(0x10000)) for _ in range(64))
    program = [word for a, b in inputs for word in (0x10, a, 0x11, b, 0x26)] + [0xFF]
    for name, simulator in (("direct", enabled), ("stalled", stalled)):
        events, writes, state, _ = simulate(f"compares_{name}", words(*program), output, simulator, cmp=True)
        compared = [event for event in events if event["header"] == 0x26]
        for (a, b), event in zip(inputs, compared, strict=True):
            if (
                (event["z_write"], event["c_write"]) != (int(a == b), int(a >= b))
                or event["a_write"] is not None or event["b_write"] is not None
                or event["extension"] is not None or event["next_pc"] != event["pc"] + 2
            ):
                raise AssertionError(f"{name}: wrong compare result for A={a:04X}, B={b:04X}: {event}")
        if writes or state[:2] != inputs[-1]:
            raise AssertionError("CMP changed the final operands or accepted a store")

    branches = assemble("""
        LDI A, 0x8000
        LDI B, 0x8000
        CMP
        JZ equal
        HALT
        equal: LDI B, 0x8001
        CMP
        JNZ not_equal
        HALT
        not_equal: LDI A, 0xF00D
        HALT
    """, enable_cmp=True)
    _, _, state, _ = simulate("compare_branches", branches, output, stalled, cmp=True)
    if state[:4] != (0xF00D, 0x8001, 0, 0):
        raise AssertionError("JZ/JNZ did not use the flags written by CMP")

    both = assemble("LDI A, 1\nLDI B, 2\nSHL A\nCMP\nHALT", enable_shl=True, enable_cmp=True)
    _, _, state, _ = simulate("both_extensions", both, output, combined, cmp=True, shl=True)
    if state[:4] != (2, 2, 1, 1):
        raise AssertionError("SHL and CMP did not coexist correctly")


def mapped_resources(yosys: str, output: Path, root: Path, *, enabled: bool) -> dict:
    common = root / "rtl/common"
    arch = root / "rtl/architectures/sm16"
    files = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv")) + sorted(arch.glob("*.sv"))
    label = "cmp" if enabled else "v1"
    netlist = output / f"area_{label}.json"
    settings = "chparam -set ENABLE_CMP 1 -set ENABLE_SHL 0 sm16_cpu; " if enabled else ""
    sources = " ".join(f'"{path.as_posix()}"' for path in files)
    command = (f"read_verilog -sv {sources}; {settings}"
               f'synth_ice40 -top sm16_cpu -json "{netlist.as_posix()}"; check -assert')
    with (output / f"area_{label}.log").open("w", encoding="utf-8") as log:
        subprocess.run([yosys, "-Q", "-T", "-p", command], cwd=ROOT,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    cells = json.loads(netlist.read_text(encoding="utf-8"))["modules"]["sm16_cpu"]["cells"]
    counts = Counter(cell["type"] for cell in cells.values())
    return {
        "lut4": counts["SB_LUT4"],
        "flip_flops": sum(count for cell, count in counts.items() if cell.startswith("SB_DFF")),
        "carry_cells": counts["SB_CARRY"],
    }


def workloads(output: Path, baseline: tuple, candidate: tuple) -> list[dict]:
    rows = []
    for pair in ("preserve_a", "zero_b"):
        outcomes = []
        for mode, simulation, cmp in (("v1", baseline, False), ("cmp", candidate, True)):
            path = ROOT / f"benchmarks/sm16/cmp/{pair}_{mode}.asm"
            image = assemble(path.read_text(encoding="utf-8"), enable_cmp=cmp)
            events, accepted_writes, state, (cycles, reads, writes) = simulate(
                f"{pair}_{mode}", image, output, simulation, cmp=cmp,
            )
            expected_reads = sum(1 + (event["extension"] is not None) + (event["header"] == 0x40) for event in events)
            if not state[-2] or writes != len(accepted_writes) or reads != expected_reads:
                raise AssertionError(f"{pair}_{mode}: wrong terminal status or bus counts")
            outcomes.append((state[:4], accepted_writes))
            rows.append({
                "workload": pair, "configuration": mode, "image_sha256": hashlib.sha256(image).hexdigest(),
                "cycles": cycles, "bytes": len(image), "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]), "accepted_data_writes": accepted_writes,
            })
            print(f"{pair}/{mode}: {cycles} cycles, {len(events)} retired, {reads} reads, {writes} writes, "
                  f"{len(image)} bytes", flush=True)
        if outcomes[0] != outcomes[1]:
            raise AssertionError(f"{pair}: final state or accepted data writes differ")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="export of the sm16-v1-sources Git tree")
    baseline = parser.parse_args().baseline.resolve()
    pinned = verify_frozen_sources(baseline)
    output = ROOT / "build/sm16_cmp"
    output.mkdir(parents=True, exist_ok=True)
    original = output / "frozen"
    original.mkdir(exist_ok=True)
    base_sim = compile_bench(original, False, enable_shl=None, source_root=baseline)
    off_sim = compile_bench(output, False)
    on_sim = compile_bench(output, False, enable_cmp=True)
    stalled_sim = compile_bench(output, True, enable_cmp=True)
    both_sim = compile_bench(output, False, enable_cmp=True, enable_shl=True)
    check_isa(output, off_sim, on_sim, stalled_sim, both_sim)
    print("PASS: CMP golden bytes, compatibility, flags, preserved state, branches, and stalls", flush=True)
    profiles = workloads(output, base_sim, on_sim)
    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for mapped resource counts.")
    sources = set(pinned) | {"verification/run_sm16_cmp.py", "verification/run_sm16_shl.py"}
    hashes = {name: source_hash(ROOT / name) for name in sorted(sources)}
    report = {
        "frozen_lock_sha256": source_hash(ROOT / "analysis/sm16-v1-lock.json"),
        "candidate_changed_source_sha256": {name: digest for name, digest in hashes.items() if pinned.get(name) != digest},
        "profiles": profiles,
        "resources": {
            "flow": subprocess.check_output([yosys, "-V"], text=True).strip() + "; synth_ice40 -top sm16_cpu",
            "scope": "16-bit CPU top (external RAM excluded), mapped cells; no physical timing",
            "frozen_v1": mapped_resources(yosys, output, baseline, enabled=False),
            "cmp_only": mapped_resources(yosys, output, ROOT, enabled=True),
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()

