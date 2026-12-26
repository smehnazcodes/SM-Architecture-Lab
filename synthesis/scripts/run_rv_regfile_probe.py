"""Verify and map an isolated two-read/one-write register file at RV widths."""

import hashlib
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RTL = "synthesis/probes/rv_register_file.sv"
BENCH = "synthesis/probes/rv_register_file_tb.sv"
SCRIPT = "synthesis/scripts/run_rv_regfile_probe.py"


def source_hash(name: str) -> str:
    return hashlib.sha256((ROOT / name).read_text(encoding="utf-8").encode("utf-8")).hexdigest()


def run_logged(args: list, log: Path) -> str:
    result = subprocess.run(args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log.write_text(result.stdout, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed; see {log}\n{result.stdout}")
    return result.stdout


def main() -> None:
    paths = {name: shutil.which(name) for name in ("iverilog", "vvp", "yosys")}
    if not all(paths.values()):
        raise SystemExit("Put iverilog, vvp and yosys on PATH.")
    output = ROOT / "build/rv_regfile_probe"
    output.mkdir(parents=True, exist_ok=True)
    report = {
        "scope": "isolated 32-entry 2R1W register file; iCE40 mapped cells, not CPU timing",
        "python": sys.version.split()[0],
        "yosys": run_logged([paths["yosys"], "-V"], output / "yosys-version.log").strip(),
        "iverilog": run_logged([paths["iverilog"], "-V"], output / "iverilog-version.log").splitlines()[0],
        "source_sha256": {name: source_hash(name) for name in (RTL, BENCH, SCRIPT)},
        "results": [],
    }
    for width in (32, 64):
        for registered in (0, 1):
            label = f"rv{width}_{'registered' if registered else 'async'}"
            executable = output / f"{label}.vvp"
            run_logged(
                [paths["iverilog"], "-g2012", "-s", "rv_register_file_tb",
                 f"-Prv_register_file_tb.XLEN={width}", f"-Prv_register_file_tb.REGISTERED_READ={registered}",
                 "-o", executable, RTL, BENCH],
                output / f"{label}_compile.log",
            )
            sim = run_logged([paths["vvp"], executable], output / f"{label}_sim.log")
            if f"PASS: XLEN={width} REGISTERED_READ={registered}" not in sim.splitlines():
                raise AssertionError(f"{label}: missing testbench PASS marker")
            netlist = output / f"{label}.json"
            command = (
                f"read_verilog -sv {RTL}; chparam -set XLEN {width} -set REGISTERED_READ {registered} rv_register_file; "
                f"synth_ice40 -top rv_register_file -json {netlist.relative_to(ROOT).as_posix()}; check -assert"
            )
            run_logged([paths["yosys"], "-Q", "-T", "-p", command], output / f"{label}_yosys.log")
            cells = json.loads(netlist.read_text(encoding="utf-8"))["modules"]["rv_register_file"]["cells"]
            counts = Counter(cell["type"] for cell in cells.values())
            row = {
                "xlen": width, "registered_read": bool(registered), "simulation": "pass",
                "lut4": counts["SB_LUT4"],
                "flip_flops": sum(n for kind, n in counts.items() if kind.startswith("SB_DFF")),
                "block_ram_4k": sum(n for kind, n in counts.items() if kind.startswith("SB_RAM40_4K")),
            }
            report["results"].append(row)
            print(f"{label}: {row['lut4']} LUT4, {row['flip_flops']} FF, {row['block_ram_4k']} BRAM", flush=True)
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
