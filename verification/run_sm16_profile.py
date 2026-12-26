"""Reproduce the frozen SM-16 v1 cycle and memory-traffic profile."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, expected, parse_trace, write_loader_words
from tools.assembler.sm16asm import assemble


LOCK = ROOT / "analysis/sm16-v1-lock.json"
WORKLOADS = ("addition", "countdown", "memory_round_trip")


def normalized_hash(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def snapshot() -> dict:
    paths = sorted(
        path for directory in ("rtl/common", "rtl/architectures/sm16")
        for path in (ROOT / directory).rglob("*.sv")
    )
    paths.extend(ROOT / f"benchmarks/sm16/{name}.asm" for name in WORKLOADS)
    paths.extend(ROOT / name for name in (
        "docs/architecture/sm16-v1.md",
        "tools/assembler/sm16asm.py",
        "verification/reference/sm16_model.py",
        "verification/tb/sm16_cpu_tb.sv",
        "verification/run_sm16_cpu.py",
        "verification/run_sm16_profile.py",
    ))
    return {
        "baseline": "SM-16 v1",
        "hash_format": "SHA-256 of UTF-8 source text with LF newlines",
        "files": {path.relative_to(ROOT).as_posix(): normalized_hash(path) for path in sorted(paths)},
    }


def check_lock(record: bool) -> str:
    current = snapshot()
    if record:
        with LOCK.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(current, stream, indent=2)
            stream.write("\n")
    baseline = json.loads(LOCK.read_text(encoding="utf-8"))
    if current != baseline:
        before, now = baseline["files"], current["files"]
        changed = [name for name in sorted(before.keys() | now.keys()) if before.get(name) != now.get(name)]
        raise SystemExit("SM-16 v1 input freeze does not match: " + ", ".join(changed))
    return normalized_hash(LOCK)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record-baseline", action="store_true", help="create a new lock; never overwrite one")
    lock_sha = check_lock(parser.parse_args().record_baseline)
    output = ROOT / "build/sm16_profile"
    output.mkdir(parents=True, exist_ok=True)
    vvp, compiled = compile_bench(output, stalls=False)
    rows = []
    for name in WORKLOADS:
        image = assemble((ROOT / f"benchmarks/sm16/{name}.asm").read_text(encoding="utf-8"))
        image_path = output / f"{name}.hex"
        write_loader_words(image_path, image)
        result = subprocess.run(
            [vvp, compiled, f"+words={image_path.as_posix()}"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        (output / f"{name}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        oracle = expected(image)
        events, _, state = parse_trace(result.stdout)
        if parse_trace(result.stdout) != oracle or not state[-2]:
            raise AssertionError(f"{name}: baseline did not agree with the model through HALT")
        metrics = [line.split()[1:] for line in result.stdout.splitlines() if line.startswith("M ")]
        if len(metrics) != 1:
            raise AssertionError(f"{name}: expected one baseline metrics line")
        cycles, reads, writes = map(int, metrics[0])
        retired = len(events)  # The terminal event was checked to be a successful HALT.
        expected_reads = sum(1 + (event["extension"] is not None) + (event["header"] == 0x40) for event in events)
        if reads != expected_reads or writes != len(oracle[1]) or cycles < retired:
            raise AssertionError(f"{name}: invalid cycle or bus counts")
        row = {
            "workload": name, "image_sha256": hashlib.sha256(image).hexdigest(),
            "bytes": len(image), "cycles": cycles, "retired": retired, "cycles_per_instruction": cycles / retired,
            "reads": reads, "writes": writes, "final_a": state[0], "final_b": state[1],
            "final_z": state[2], "final_c": state[3],
        }
        rows.append(row)
        print(f"{name}: {cycles} cycles, {retired} retired, {reads} reads, {writes} writes", flush=True)
    report = {"baseline_lock_sha256": lock_sha, "python": sys.version.split()[0], "profiles": rows}
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

