"""Verify opt-in SHL and measure it against the frozen SM-16 v1 sources."""

import argparse
import hashlib
import json
import random
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, expected, fixtures, parse_trace, words, write_loader_words
from tools.assembler.sm16asm import AssemblyError, assemble


LOCK = ROOT / "analysis/sm16-v1-lock.json"
PAIRS = ("live_b", "equal_b")


def source_hash(path: Path) -> str:
    return hashlib.sha256(path.read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def verify_frozen_sources(baseline: Path) -> dict:
    if source_hash(baseline / "analysis/sm16-v1-lock.json") != source_hash(LOCK):
        raise ValueError("baseline source manifest differs from the lab's v1 manifest")
    pinned = json.loads(LOCK.read_text(encoding="utf-8"))["files"]
    for name, digest in pinned.items():
        if source_hash(baseline / name) != digest:
            raise ValueError(f"frozen SM-16 v1 source mismatch: {name}")
    return pinned


def simulate(label: str, image: bytes, build: Path, sim: tuple[str, Path], *, enabled: bool) -> tuple:
    image_file = build / f"{label}.hex"
    write_loader_words(image_file, image)
    result = subprocess.run(
        [*sim, f"+words={image_file.as_posix()}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    (build / f"{label}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"{label}: simulation failed\n{result.stdout}{result.stderr}")
    actual = parse_trace(result.stdout)
    oracle = expected(image, enable_shl=enabled)
    if actual != oracle:
        for index, (rtl, reference) in enumerate(zip(actual[0], oracle[0])):
            if rtl != reference:
                raise AssertionError(f"{label}: event {index}: RTL {rtl}; model {reference}")
        raise AssertionError(f"{label}: event count, accepted writes, or terminal state differs")
    measurements = [line.split()[1:] for line in result.stdout.splitlines() if line.startswith("M ")]
    if len(measurements) != 1:
        raise AssertionError(f"{label}: expected one measurement record")
    return (*actual, tuple(map(int, measurements[0])))


def check_isa(build: Path, disabled: tuple[str, Path], enabled: tuple[str, Path], stalled: tuple[str, Path]) -> None:
    if assemble("SHL A", enable_shl=True) != bytes.fromhex("25 00"):
        raise AssertionError("incorrect SHL header bytes")
    for source, option in (("SHL A", False), ("SHL B", True), ("SHL A, 1", True), ("SHL", True)):
        try:
            assemble(source, enable_shl=option)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input: {source!r} at enabled={option}")
    for name, image in fixtures().items():
        simulate(f"compatible_{name}", image, build, enabled, enabled=True)

    events, _, _, _ = simulate("disabled_opcode", words(0x0025), build, disabled, enabled=False)
    if events != [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]:
        raise AssertionError("v1 compatibility mode must reject SHL")
    simulate("reserved_high_byte", words(0x0125), build, enabled, enabled=True)

    edges = (0, 1, 0x7FFF, 0x8000, 0x8001, 0xFFFF)
    rng = random.Random(37849)
    inputs = edges + tuple(rng.randrange(0x10000) for _ in range(64))
    program = [0x11, 0xBEEF]
    for value in inputs:
        program.extend((0x10, value, 0x25))
    program.append(0xFF)
    for label, sim in (("direct", enabled), ("stalled", stalled)):
        events, _, terminal, _ = simulate(f"shifts_{label}", words(*program), build, sim, enabled=True)
        shifts = [event for event in events if event["header"] == 0x25]
        for value, event in zip(inputs, shifts, strict=True):
            result = (value << 1) & 0xFFFF
            if (
                (event["a_write"], event["z_write"], event["c_write"]) != (result, int(result == 0), value >> 15)
                or event["b_write"] is not None or event["extension"] is not None
                or event["next_pc"] != event["pc"] + 2
            ):
                raise AssertionError(f"{label}: incorrect shift data/flags for 0x{value:04X}: {event}")
        if terminal[1] != 0xBEEF:
            raise AssertionError("SHL modified B")

    branch = assemble("""
        LDI A, 0x8000
        SHL A
        JZ zero
        LDI B, 0xBAD
        HALT
        zero: LDI A, 1
        SHL A
        JNZ nonzero
        LDI B, 0xBAD
        nonzero: HALT
    """, enable_shl=True)
    _, _, terminal, _ = simulate("shift_branches", branch, build, stalled, enabled=True)
    if terminal[:4] != (2, 0, 0, 0):
        raise AssertionError("conditional branches did not use the flags written by SHL")


def area(yosys: str, build: Path, source_root: Path, *, enabled: bool) -> dict:
    common = source_root / "rtl/common"
    arch = source_root / "rtl/architectures/sm16"
    files = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv")) + sorted(arch.glob("*.sv"))
    name = "shl" if enabled else "frozen_v1"
    netlist = build / f"{name}.json"
    sources = " ".join(f'"{source.as_posix()}"' for source in files)
    options = "chparam -set ENABLE_SHL 1 sm16_cpu; " if enabled else ""
    commands = (f"read_verilog -sv {sources}; {options}"
                f'synth_ice40 -top sm16_cpu -json "{netlist.as_posix()}"; check -assert')
    with (build / f"area_{name}.log").open("w", encoding="utf-8") as log:
        subprocess.run([yosys, "-Q", "-T", "-p", commands], cwd=ROOT, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    cells = json.loads(netlist.read_text(encoding="utf-8"))["modules"]["sm16_cpu"]["cells"]
    counts = Counter(cell["type"] for cell in cells.values())
    return {
        "lut4": counts["SB_LUT4"],
        "flip_flops": sum(count for cell, count in counts.items() if cell.startswith("SB_DFF")),
        "carry_cells": counts["SB_CARRY"],
    }


def run_pairs(build: Path, baseline: tuple[str, Path], candidate: tuple[str, Path]) -> list[dict]:
    rows = []
    for name in PAIRS:
        final_states = []
        for suffix, sim, enabled in (("v1", baseline, False), ("shl", candidate, True)):
            source = ROOT / f"benchmarks/sm16/shl/{name}_{suffix}.asm"
            image = assemble(source.read_text(encoding="utf-8"), enable_shl=enabled)
            events, accepted_writes, state, (cycles, reads, writes) = simulate(
                f"{name}_{suffix}", image, build, sim, enabled=enabled
            )
            expected_reads = sum(1 + (event["extension"] is not None) for event in events)
            if not state[-2] or accepted_writes or writes or reads != expected_reads:
                raise AssertionError(f"{name}_{suffix}: invalid CPU-workload traffic or outcome")
            final_states.append(state[:4])
            row = {
                "workload": name, "configuration": suffix, "image_sha256": hashlib.sha256(image).hexdigest(),
                "bytes": len(image), "cycles": cycles, "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]),
            }
            rows.append(row)
            print(f"{name}/{suffix}: {cycles} cycles, {len(events)} retired, {reads} reads, {len(image)} bytes", flush=True)
        if final_states[0] != final_states[1]:
            raise AssertionError(f"{name}: workloads are not state-equivalent")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="export of the sm16-v1-sources Git tree")
    args = parser.parse_args()
    baseline = args.baseline.resolve()
    pinned = verify_frozen_sources(baseline)
    build = ROOT / "build/sm16_shl"
    build.mkdir(parents=True, exist_ok=True)
    original_build = build / "frozen"
    original_build.mkdir(exist_ok=True)
    original = compile_bench(original_build, False, enable_shl=None, source_root=baseline)
    disabled = compile_bench(build, False)
    enabled = compile_bench(build, False, enable_shl=True)
    stalled = compile_bench(build, True, enable_shl=True)
    check_isa(build, disabled, enabled, stalled)
    print("PASS: SHL goldens, compatibility, flags, reserved headers, branch behavior, and stalls", flush=True)
    profiles = run_pairs(build, original, enabled)

    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for the fixed-width resource comparison.")
    paths = sorted(set(pinned) | {Path(__file__).relative_to(ROOT).as_posix()})
    report = {
        "frozen_lock_sha256": source_hash(LOCK),
        "candidate_inputs_changed": {name: source_hash(ROOT / name) for name in paths if name not in pinned or source_hash(ROOT / name) != pinned[name]},
        "profiles": profiles,
        "combinational_and_sequential_resources": {
            "flow": subprocess.check_output([yosys, "-V"], text=True).strip() + "; synth_ice40 -top sm16_cpu",
            "scope": "16-bit CPU top, external RAM excluded, mapped cells (not placed or routed)",
            "v1": area(yosys, build, baseline, enabled=False),
            "shl": area(yosys, build, ROOT, enabled=True),
        },
    }
    (build / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()

