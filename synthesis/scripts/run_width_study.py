"""Measure identical registered SM datapaths on one FPGA at four widths."""

import hashlib
import json
import shutil
import statistics
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TOP = "width_datapath"
WIDTHS = (8, 16, 32, 64)
SEEDS = (7, 19, 43)
CLOCK_MHZ = 25
TARGET = ("--hx8k", "--package", "ct256")


def run(args: list, log: Path) -> None:
    with log.open("w", encoding="utf-8") as stream:
        subprocess.run(args, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)


def source_names() -> list[str]:
    common = ROOT / "rtl/common"
    files = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv"))
    files.append(ROOT / "synthesis/scripts/width_datapath.sv")
    return [path.relative_to(ROOT).as_posix() for path in files]


def version(tool: str, flag: str) -> str:
    return subprocess.check_output([tool, flag], stderr=subprocess.STDOUT, text=True).strip()


def main() -> None:
    yosys, nextpnr = shutil.which("yosys"), shutil.which("nextpnr-ice40")
    if not yosys or not nextpnr:
        raise SystemExit("Put yosys and nextpnr-ice40 on PATH.")
    work = ROOT / "build/width_study"
    work.mkdir(parents=True, exist_ok=True)
    sources = source_names()
    report = {
        "yosys": version(yosys, "-V"), "nextpnr": version(nextpnr, "--version"),
        "target": "iCE40 HX8K CT256", "constraint_mhz": CLOCK_MHZ, "seeds": SEEDS,
        "source_sha256": {
            name: hashlib.sha256((ROOT / name).read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            for name in sources + ["synthesis/scripts/run_width_study.py"]
        },
        "hash_format": "SHA-256 of UTF-8 source text with LF newlines",
        "widths": [],
    }

    for width in WIDTHS:
        directory = work / str(width)
        directory.mkdir(exist_ok=True)
        mapped = (directory / "mapped.json").relative_to(ROOT).as_posix()
        commands = (
            "read_verilog -sv " + " ".join(sources) + f"; chparam -set WIDTH {width} {TOP}; "
            f"synth_ice40 -top {TOP} -json {mapped}; check -assert"
        )
        run([yosys, "-Q", "-T", "-p", commands], directory / "yosys.log")
        cells = json.loads((ROOT / mapped).read_text(encoding="utf-8"))["modules"][TOP]["cells"]
        cell_types = [cell["type"] for cell in cells.values()]
        rows = []
        for seed in SEEDS:
            routed = directory / f"seed{seed}.json"
            run(
                [nextpnr, *TARGET, "--json", mapped, "--pcf-allow-unconstrained",
                 "--freq", str(CLOCK_MHZ), "--seed", str(seed), "--timing-allow-fail",
                 "--report", routed, "--asc", directory / f"seed{seed}.asc"],
                directory / f"seed{seed}.log",
            )
            result = json.loads(routed.read_text(encoding="utf-8"))
            clocks = list(result["fmax"].values())
            if len(clocks) != 1:
                raise ValueError(f"expected a single timed clock at WIDTH={width}, seed={seed}")
            timed_clock = clocks[0]
            if abs(timed_clock["constraint"] - CLOCK_MHZ) > 0.001 or timed_clock["achieved"] <= 0:
                raise ValueError(f"unusable clock report at WIDTH={width}, seed={seed}")
            freq = timed_clock["achieved"]
            critical = next(
                path["path"] for path in result["critical_paths"]
                if path["from"] == path["to"] and path["from"].startswith("posedge ")
            )
            rows.append({
                "seed": seed, "fmax_mhz": freq, "period_ns": 1000 / freq,
                "logic_cells": result["utilization"]["ICESTORM_LC"]["used"],
                "critical_start": critical[0]["from"]["cell"],
                "critical_end": critical[-1]["to"]["cell"],
            })
        entry = {
            "width": width, "lut4": cell_types.count("SB_LUT4"),
            "flip_flops": sum(cell.startswith("SB_DFF") for cell in cell_types),
            "carry_cells": cell_types.count("SB_CARRY"), "routes": rows,
        }
        report["widths"].append(entry)
        frequency = statistics.median(row["fmax_mhz"] for row in rows)
        print(f"WIDTH={width:2}: {entry['lut4']:3} LUT4, {entry['flip_flops']:3} FF, median Fmax {frequency:.2f} MHz",
              flush=True)
    (work / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
