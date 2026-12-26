"""Shared simulation and mapping operations for fixed-width feature studies."""

import json
import subprocess
from collections import Counter
from pathlib import Path

from run_sm16_cpu import ROOT, expected, parse_trace, write_loader_words


def simulate(
    label: str, image: bytes, output: Path, simulator: tuple[str, Path],
    *, plusargs: tuple[str, ...] = (), **features: bool,
) -> tuple:
    image_path = output / f"{label}.hex"
    write_loader_words(image_path, image)
    result = subprocess.run([*simulator, f"+words={image_path.as_posix()}", *plusargs],
                            cwd=ROOT, capture_output=True, text=True)
    (output / f"{label}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"{label}: simulation failed\n{result.stdout}{result.stderr}")
    if "+reset_probe" in plusargs and "RESET_OK" not in result.stdout.splitlines():
        raise AssertionError(f"{label}: reset probe did not complete")
    observed = parse_trace(result.stdout)
    oracle = expected(image, **features)
    if observed != oracle:
        for index, (rtl, reference) in enumerate(zip(observed[0], oracle[0])):
            if rtl != reference:
                raise AssertionError(f"{label}: event {index}: RTL {rtl}; model {reference}")
        raise AssertionError(f"{label}: event count, accepted stores, or terminal state differs")
    metrics = [line.split()[1:] for line in result.stdout.splitlines() if line.startswith("M ")]
    if len(metrics) != 1:
        raise AssertionError(f"{label}: expected one measurement record")
    return (*observed, tuple(map(int, metrics[0])))


def map_cpu(yosys: str, output: Path, label: str, root: Path, features: dict[str, bool]) -> dict:
    common = root / "rtl/common"
    arch = root / "rtl/architectures/sm16"
    files = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv")) + sorted(arch.glob("*.sv"))
    netlist = output / f"area_{label}.json"
    sources = " ".join(f'"{path.as_posix()}"' for path in files)
    params = " ".join(f"-set {name} {int(enabled)}" for name, enabled in features.items())
    settings = f"chparam {params} sm16_cpu; " if params else ""
    command = (f"read_verilog -sv {sources}; {settings}"
               f'synth_ice40 -top sm16_cpu -json "{netlist.as_posix()}"; check -assert')
    with (output / f"area_{label}.log").open("w", encoding="utf-8") as log:
        subprocess.run([yosys, "-Q", "-T", "-p", command], cwd=ROOT, stdout=log,
                       stderr=subprocess.STDOUT, check=True)
    cells = json.loads(netlist.read_text(encoding="utf-8"))["modules"]["sm16_cpu"]["cells"]
    counts = Counter(cell["type"] for cell in cells.values())
    return {
        "lut4": counts["SB_LUT4"],
        "flip_flops": sum(count for cell, count in counts.items() if cell.startswith("SB_DFF")),
        "carry_cells": counts["SB_CARRY"],
    }
