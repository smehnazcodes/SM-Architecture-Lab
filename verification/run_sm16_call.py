"""Verify CALL/RET and compare it with the frozen stack-only SM-16."""

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from run_sm16_cpu import ROOT, compile_bench, fixtures, words
from run_sm16_shl import source_hash
from run_sm16_stack import check_sp
from sm16_experiment import map_cpu, simulate
from tools.assembler.sm16asm import AssemblyError, assemble
from verification.reference.sm16_model import Machine


BENCHMARKS = ROOT / "benchmarks/sm16/call"
LOCK = ROOT / "analysis/sm16-stack-lock.json"


def verify_stack_baseline(baseline: Path) -> dict:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    for name, digest in lock["files"].items():
        if source_hash(baseline / name) != digest:
            raise ValueError(f"frozen stack-only source mismatch: {name}")
    return lock


def check_isa(output: Path, disabled: tuple, enabled: tuple, stalled: tuple, no_stack: tuple) -> None:
    feature = {"enable_stack": True, "enable_call_ret": True}
    if assemble("CALL done\nHALT\ndone: RET", **feature) != bytes.fromhex("52 00 06 00 ff 00 53 00"):
        raise AssertionError("wrong CALL/RET encoding or CALL label byte address")
    for source, options in (
        ("CALL 0", {"enable_stack": True}), ("RET", {"enable_stack": True}),
        ("CALL 0", {"enable_call_ret": True}), ("CALL 1", feature),
        ("CALL 0x4000", feature), ("RET A", feature), ("CALL", feature),
    ):
        try:
            assemble(source, **options)
        except AssemblyError:
            continue
        raise AssertionError(f"assembler accepted invalid input {source!r}")
    try:
        Machine(enable_call_ret=True)
    except ValueError:
        pass
    else:
        raise AssertionError("reference model enabled CALL/RET without a stack")

    for name, image in fixtures().items():
        simulate(f"compatible_{name}", image, output, enabled, **feature)

    illegal = [{"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None}]
    for header, simulator, options in (
        (0x52, disabled, {"enable_stack": True}), (0x53, disabled, {"enable_stack": True}),
        (0x52, no_stack, {}), (0x53, no_stack, {}),
        (0x0152, enabled, feature), (0x0153, enabled, feature),
    ):
        events, writes, _, (_, reads, _) = simulate(f"illegal_{header:04x}_{len(options)}", words(header),
                                                    output, simulator, **options)
        if events != illegal or writes or reads != 1:
            raise AssertionError(f"0x{header:04X}: expected illegal-header fault without operand fetch")

    # Cross the original byte boundary in the return address and preserve nontrivial flags.
    nested = assemble(
        "JMP start\n" + "NOP\n" * 128 +
        "start: SUB\nLDI A, 0xBEEF\nLDI B, 0xCAFE\nCALL outer\nHALT\n"
        "outer: CALL inner\nRET\ninner: RET\n", **feature,
    )
    for name, simulator in (("direct", enabled), ("stalled", stalled)):
        label = f"nested_high_{name}"
        events, writes, state, _ = simulate(label, nested, output, simulator, **feature)
        calls = [event for event in events if event.get("header") == 0x52]
        returns = [event for event in events if event.get("header") == 0x53]
        golden_writes = [(0x3FFE, 0x0112), (0x3FFC, 0x0118)]
        if (writes != golden_writes or [event["sp_write"] for event in calls] != [0x3FFE, 0x3FFC]
                or [event["next_pc"] for event in returns] != [0x0118, 0x0112]
                or [event["sp_write"] for event in returns] != [0x3FFE, 0x4000]
                or state[:4] != (0xBEEF, 0xCAFE, 1, 1)):
            raise AssertionError(f"{label}: return addresses, stack order, or register/flag state incorrect")
        check_sp(output, label, 0x4000)

    for target, cause in ((0x0101, "misaligned_access"), (0x4000, "unmapped_access")):
        label = f"call_bad_{target:04x}"
        events, writes, _, (_, reads, write_requests) = simulate(
            label, words(0x52, target), output, stalled, **feature,
        )
        if (events != [{"kind": "fault", "pc": 0, "cause": cause, "bad_address": target}]
                or writes or (reads, write_requests) != (2, 0)):
            raise AssertionError(f"{label}: bad CALL target issued a data request")
        check_sp(output, label, 0x4000)

        label = f"return_bad_{target:04x}"
        image = words(0x10, target, 0x50, 0x10, 0xBEEF, 0x53, 0xFF)
        events, writes, state, (_, reads, write_requests) = simulate(label, image, output, stalled, **feature)
        if (events[-1] != {"kind": "fault", "pc": 10, "cause": cause, "bad_address": target}
                or state[:4] != (0xBEEF, 0, 0, 0) or writes != [(0x3FFE, target)]
                or (reads, write_requests) != (7, 1)):
            raise AssertionError(f"{label}: invalid return changed architectural state")
        check_sp(output, label, 0x3FFE)

    missing_ext = words(0x30, 0x3FFE) + bytes(0x3FFA) + words(0x52)
    events, writes, _, _ = simulate("call_missing_extension", missing_ext, output, enabled, **feature)
    if events[-1] != {"kind": "fault", "pc": 0x3FFE, "cause": "unmapped_access", "bad_address": 0x4000} or writes:
        raise AssertionError("CALL with an unmapped extension issued a stack write")
    check_sp(output, "call_missing_extension", 0x4000)

    events, writes, _, (_, reads, write_requests) = simulate(
        "empty_return", words(0x53), output, stalled, **feature,
    )
    if (events != [{"kind": "fault", "pc": 0, "cause": "stack_underflow", "bad_address": 0x4000}]
            or writes or (reads, write_requests) != (1, 0)):
        raise AssertionError("empty RET touched data RAM")
    check_sp(output, "empty_return", 0x4000)

    events, writes, _, (_, reads, write_requests) = simulate(
        "recursive_overflow", words(0x52, 0), output, stalled, **feature,
    )
    if (events[-1] != {"kind": "fault", "pc": 0, "cause": "stack_overflow", "bad_address": 0x3EFE}
            or writes != [(address, 4) for address in range(0x3FFE, 0x3EFE, -2)]
            or (reads, write_requests) != (258, 128)):
        raise AssertionError("129th nested CALL incorrectly touched the full stack")
    check_sp(output, "recursive_overflow", 0x3F00)

    bad_on_full = words(*([0x50] * 128), 0x52, 0x4001)
    events, writes, _, (_, _, write_requests) = simulate("bad_call_on_full", bad_on_full, output, stalled, **feature)
    if (events[-1] != {"kind": "fault", "pc": 256, "cause": "misaligned_access", "bad_address": 0x4001}
            or len(writes) != 128 or write_requests != 128):
        raise AssertionError("CALL did not validate its target before testing overflow")
    check_sp(output, "bad_call_on_full", 0x3F00)

    image = assemble((BENCHMARKS / "single_call.asm").read_text(encoding="utf-8"), **feature)
    _, writes, state, _ = simulate("call_ret_reset", image, output, stalled,
                                    plusargs=("+reset_probe", "+probe_data=0004"), **feature)
    if writes != [(0x3FFE, 4)] or state[:4] != (0xBEEF, 0, 0, 0):
        raise AssertionError("reset during CALL/RET corrupted the restarted run")
    check_sp(output, "call_ret_reset", 0x4000)


def workloads(output: Path, baseline: tuple, candidate: tuple) -> list[dict]:
    rows = []
    for pair in ("single", "nested"):
        outcomes = []
        for mode, simulator, call_ret in (("stack", baseline, False), ("call", candidate, True)):
            label = f"{pair}_{mode}"
            image = assemble((BENCHMARKS / f"{label}.asm").read_text(encoding="utf-8"),
                             enable_stack=True, enable_call_ret=call_ret)
            events, stored, state, (cycles, reads, writes) = simulate(
                label, image, output, simulator, enable_stack=True, enable_call_ret=call_ret,
            )
            expected_reads = sum(1 + (event["extension"] is not None) +
                                 (event["header"] in (0x51, 0x53)) for event in events)
            if not state[-2] or writes != len(stored) or reads != expected_reads:
                raise AssertionError(f"{label}: wrong terminal status or traffic")
            check_sp(output, label, 0x4000)
            # Layouts differ, so each model checks the saved PC; the slot sequence is comparable.
            outcomes.append((state[:4], [address for address, _ in stored]))
            rows.append({
                "workload": pair, "configuration": mode, "image_sha256": hashlib.sha256(image).hexdigest(),
                "cycles": cycles, "bytes": len(image), "retired": len(events), "reads": reads, "writes": writes,
                "final_a_b_z_c": list(state[:4]), "final_sp": 0x4000, "accepted_stack_writes": stored,
            })
            print(f"{pair}/{mode}: {cycles} cycles, {len(events)} retired, {reads} reads, "
                  f"{writes} writes, {len(image)} bytes", flush=True)
        if outcomes[0] != outcomes[1]:
            raise AssertionError(f"{pair}: final state or stack write addresses differ")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path, help="export of sm16-stack-sources")
    baseline = parser.parse_args().baseline.resolve()
    lock = verify_stack_baseline(baseline)
    output = ROOT / "build/sm16_call"
    output.mkdir(parents=True, exist_ok=True)
    original = output / "frozen"
    original.mkdir(exist_ok=True)
    base_sim = compile_bench(original, False, enable_stack=True, source_root=baseline)
    off_sim = compile_bench(output, False, enable_stack=True)
    on_sim = compile_bench(output, False, enable_stack=True, enable_call_ret=True)
    stalled_sim = compile_bench(output, True, enable_stack=True, enable_call_ret=True)
    no_stack = compile_bench(output, False, enable_call_ret=True)
    check_isa(output, off_sim, on_sim, stalled_sim, no_stack)
    print("PASS: CALL/RET encodings, nesting, precise faults, stalls, and reset", flush=True)
    profiles = workloads(output, base_sim, on_sim)

    yosys = shutil.which("yosys")
    if not yosys:
        raise SystemExit("Put yosys on PATH for mapped resource counts.")
    pinned = lock["files"]
    inputs = set(pinned) | {"verification/run_sm16_call.py"}
    hashes = {name: source_hash(ROOT / name) for name in sorted(inputs)}
    report = {
        "stack_lock_sha256": source_hash(LOCK),
        "stack_baseline_tree": lock["git_tree"],
        "candidate_changed_source_sha256": {name: digest for name, digest in hashes.items() if pinned.get(name) != digest},
        "profiles": profiles,
        "resources": {
            "flow": subprocess.check_output([yosys, "-V"], text=True).strip() + "; synth_ice40 -top sm16_cpu",
            "scope": "16-bit CPU top (external RAM excluded), mapped cells; no physical timing",
            "stack_only": map_cpu(yosys, output, "stack", baseline, {"ENABLE_STACK": True}),
            "stack_with_call": map_cpu(yosys, output, "call", ROOT, {"ENABLE_STACK": True, "ENABLE_CALL_RET": True}),
        },
    }
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("PASS: paired workload outcomes and mapped resource counts written.")


if __name__ == "__main__":
    main()

