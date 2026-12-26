"""Map and route the SM-32/64 8 KiB low-pin-count probe on iCE40 HX8K."""

import hashlib
import json
import shutil
import statistics
import struct
import subprocess
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TARGET = ("--hx8k", "--package", "ct256")
SEEDS = (7, 19, 43)
CONSTRAINT = 25
# addi a0,zero,7; addi a1,zero,5; add a0,a0,a1; sw a0,256(x0); lw a0,256(x0); ebreak.
WORDS = (0x00700513, 0x00500593, 0x00B50533, 0x10A02023, 0x10002503, 0x00100073)


def run(command, log):
    with log.open("w", encoding="utf-8") as output:
        return subprocess.run(command, cwd=ROOT, stdout=output, stderr=subprocess.STDOUT).returncode


def version(tool, flag):
    return subprocess.check_output([tool, flag], text=True, stderr=subprocess.STDOUT).strip()


def main():
    yosys, nextpnr = shutil.which("yosys"), shutil.which("nextpnr-ice40")
    if not yosys or not nextpnr:
        raise SystemExit("Put yosys and nextpnr-ice40 on PATH.")
    build = ROOT / "build/riscv_fpga"
    build.mkdir(parents=True, exist_ok=True)
    rtl = sorted(path.relative_to(ROOT).as_posix() for arch in ("riscv", "sm32", "sm64")
                 for path in (ROOT / "rtl/architectures" / arch).glob("*.sv"))
    rtl += ["synthesis/probes/rv_register_file.sv", "synthesis/probes/rv_system_probe.sv"]
    image = struct.pack("<6I", *WORDS)
    report = {
        "target": "iCE40 HX8K CT256; no board I/O constraints", "ram_bytes": 8192,
        "constraint_mhz": CONSTRAINT, "seeds": SEEDS,
        "yosys": version(yosys, "-V"), "nextpnr": version(nextpnr, "--version"),
        "program_sha256": hashlib.sha256(image).hexdigest(),
        "source_sha256": {path: hashlib.sha256((ROOT / path).read_text(encoding="utf-8").encode()).hexdigest()
                          for path in rtl + ["synthesis/scripts/run_riscv_fpga.py"]},
        "widths": [],
    }
    for xlen in (32, 64):
        work = build / f"rv{xlen}"
        work.mkdir(exist_ok=True)
        init = work / "image.hex"
        beat = xlen // 8
        init.write_text("".join(f"{int.from_bytes(image[i:i+beat], 'little'):0{2*beat}x}\n"
                                for i in range(0, len(image), beat)), encoding="ascii")
        # Let Yosys read the same word image regardless of the host workspace path.
        init_path = init.relative_to(ROOT).as_posix()
        netlist = work / "mapped.json"
        mapped_path = netlist.relative_to(ROOT).as_posix()
        commands = ("read_verilog -sv " + " ".join(rtl) + "; "
                    f'chparam -set XLEN {xlen} -set INIT_FILE "{init_path}" rv_system_probe; '
                    f"synth_ice40 -top rv_system_probe -json {mapped_path}; check -assert")
        if run([yosys, "-Q", "-T", "-p", commands], work / "yosys.log"):
            raise SystemExit(f"RV{xlen} mapping failed; see {work / 'yosys.log'}")
        cells = json.loads(netlist.read_text(encoding="utf-8"))["modules"]["rv_system_probe"]["cells"]
        counts = Counter(cell["type"] for cell in cells.values())
        entry = {
            "xlen": xlen, "lut4": counts["SB_LUT4"],
            "flip_flops": sum(n for cell, n in counts.items() if cell.startswith("SB_DFF")),
            "block_ram_4k": sum(n for cell, n in counts.items() if cell.startswith("SB_RAM40_4K")),
            "routes": [],
        }
        for seed in SEEDS:
            result = work / f"seed{seed}.json"
            log = work / f"seed{seed}.log"
            status = run([nextpnr, *TARGET, "--json", netlist, "--pcf-allow-unconstrained",
                          "--freq", str(CONSTRAINT), "--seed", str(seed), "--timing-allow-fail",
                          "--report", result, "--asc", work / f"seed{seed}.asc"], log)
            if status or not result.is_file():
                raise SystemExit(f"RV{xlen} routing failed at seed {seed}; see {log}")
            metrics = json.loads(result.read_text(encoding="utf-8"))
            clocks = list(metrics["fmax"].values())
            if len(clocks) != 1 or clocks[0]["achieved"] <= 0:
                raise AssertionError(f"RV{xlen}: expected one timed internal clock")
            entry["routes"].append({"seed": seed, "fmax_mhz": clocks[0]["achieved"],
                                    "logic_cells": metrics["utilization"]["ICESTORM_LC"]["used"],
                                    "block_ram_4k": metrics["utilization"]["ICESTORM_RAM"]["used"]})
        report["widths"].append(entry)
        median = statistics.median(row["fmax_mhz"] for row in entry["routes"])
        print(f"RV{xlen}: {entry['lut4']} LUTs, {entry['block_ram_4k']} BRAM, median {median:.2f} MHz",
              flush=True)
    (build / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
