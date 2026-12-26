"""Compare SM-16 SystemVerilog retirement and fault events with the ISA model."""

import random
import shutil
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

from reference.sm16_model import Fault, Machine, State

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.assembler.sm16asm import assemble  # noqa: E402


def words(*values: int) -> bytes:
    return b"".join(value.to_bytes(2, "little") for value in values)


def fixtures() -> dict[str, bytes]:
    combined = assemble("""
        NOP
        LDI A, 0xFFFF
        LDI B, 1
        ADD
        JNZ unexpected
        JZ borrow
        HALT
        borrow: SUB
        AND
        LDI B, 0x8000
        OR
        XOR
        STA 0x0100
        LDI A, 0
        LDA 0x0100
        JMP done
        unexpected: LDI A, 0xDEAD
        done: HALT
    """)
    high_header = words(0x30, 0x3FFE) + bytes(0x3FFA)
    program = [0x10, 0x1234, 0x11, 0x8001]
    rng = random.Random(37849)
    for _ in range(96):
        operand = rng.randrange(0x10000)
        program.extend((0x11, operand, rng.randrange(0x20, 0x25)))
    program.append(0xFF)

    return {
        "all_operations": combined,
        "seeded_arithmetic": words(*program),
        "memory_round_trip": assemble(
            (ROOT / "benchmarks/sm16/memory_round_trip.asm").read_text(encoding="utf-8")
        ),
        "loader_no_alias": words(0x10, 0xBEEF, 0x41, 0x0100, 0x40, 0x0100, 0xFF),
        "untaken_bad_targets": words(0x31, 0xFFFF, 0x21, 0x32, 0x4000, 0xFF),
        "misaligned_branch": words(0x30, 0xFFFF),
        "unmapped_branch": words(0x30, 0x4000),
        "misaligned_load": words(0x40, 0x0101),
        "unmapped_store": words(0x10, 0xAAAA, 0x41, 0x4000),
        "reserved_header": words(0x0110),
        "unknown_opcode": words(0x0012),
        "unmapped_extension": high_header + words(0x10),
        "unmapped_header": high_header + words(0x00),
        "writable_code": words(0x10, 0xFF, 0x41, 12, 0x30, 12),
    }


def expected(
    image: bytes, *, enable_shl: bool = False, enable_cmp: bool = False, enable_mov: bool = False,
    enable_indirect: bool = False, enable_stack: bool = False, enable_call_ret: bool = False
) -> tuple[list[dict], list[tuple[int, int]], tuple[int, ...]]:
    machine = Machine(enable_shl=enable_shl, enable_cmp=enable_cmp, enable_mov=enable_mov,
                      enable_indirect=enable_indirect, enable_stack=enable_stack, enable_call_ret=enable_call_ret)
    machine.load_image(image)
    machine.start()
    events = []
    writes = []
    for _ in range(1000):
        event = machine.step()
        fields = asdict(event)
        if fields.get("sp_write") is None:
            fields.pop("sp_write", None)
        events.append(fields)
        if isinstance(event, Fault):
            break
        if event.memory_address is not None:
            writes.append((event.memory_address, event.memory_data))
        if event.halted:
            break
    else:
        raise AssertionError("reference did not reach a terminal state")
    state = (machine.a, machine.b, machine.z, machine.c, machine.pc,
             int(machine.state is State.HALTED), int(machine.state is State.FAULTED))
    return events, writes, state


def parse_trace(stdout: str) -> tuple[list[dict], list[tuple[int, int]], tuple[int, ...]]:
    events = []
    writes = []
    state = None
    causes = {1: "misaligned_access", 2: "unmapped_access", 3: "illegal_header",
              4: "stack_overflow", 5: "stack_underflow"}
    for line in stdout.splitlines():
        if not line.strip():
            continue
        kind, *fields = line.split()
        if kind == "R":
            pc, header, ext_valid, ext, next_pc, write_a, write_b, value, flags, z, c, store, address, data, halt = (
                int(field, 16) for field in fields
            )
            events.append({
                "kind": "retire", "pc": pc, "header": header, "extension": ext if ext_valid else None,
                "next_pc": next_pc, "a_write": value if write_a else None,
                "b_write": value if write_b else None, "z_write": z if flags else None,
                "c_write": c if flags else None, "memory_address": address if store else None,
                "memory_data": data if store else None, "halted": bool(halt),
            })
        elif kind == "P":
            if not events or events[-1]["kind"] != "retire" or "sp_write" in events[-1]:
                raise AssertionError("stack write without a unique retirement record")
            events[-1]["sp_write"] = int(fields[0], 16)
        elif kind == "F":
            pc, cause, address = (int(field, 16) for field in fields)
            events.append({
                "kind": "fault", "pc": pc, "cause": causes[cause],
                "bad_address": None if cause == 3 else address,
            })
        elif kind == "W":
            address, data = (int(field, 16) for field in fields)
            writes.append((address, data))
        elif kind == "S":
            if state is not None:
                raise AssertionError("multiple terminal snapshots")
            state = tuple(int(field, 16) for field in fields)
    if state is None:
        raise AssertionError("missing final architectural state")
    return events, writes, state


def write_loader_words(destination: Path, image: bytes) -> None:
    destination.write_text(
        "".join(f"{int.from_bytes(image[i:i+2], 'little'):04X}\n" for i in range(0, len(image), 2)),
        encoding="ascii",
    )


def compile_bench(
    output: Path, stalls: bool, *, enable_shl: bool | None = False,
    enable_cmp: bool | None = None, enable_mov: bool | None = None,
    enable_indirect: bool | None = None, enable_stack: bool | None = None,
    enable_call_ret: bool | None = None, source_root: Path = ROOT
) -> tuple[str, Path]:
    iverilog, vvp = shutil.which("iverilog"), shutil.which("vvp")
    if not iverilog or not vvp:
        raise SystemExit("Put iverilog and vvp on PATH (see the Milestone 1 Windows tool notes).")
    common = source_root / "rtl" / "common"
    arch = source_root / "rtl" / "architectures" / "sm16"
    sources = sorted((common / "cells").glob("*.sv")) + sorted(common.glob("sm_*.sv")) + sorted(arch.glob("*.sv"))
    mode = (stalls, enable_shl, enable_cmp, enable_mov, enable_indirect, enable_stack, enable_call_ret)
    suffix = "_".join(str(int(bool(setting))) for setting in mode)
    compiled = output / f"sm16_cpu_{suffix}.vvp"
    settings = [f"-Psm16_cpu_tb.STALL_MODE={int(stalls)}"]
    if enable_shl is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_SHL={int(enable_shl)}")
    if enable_cmp is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_CMP={int(enable_cmp)}")
    if enable_mov is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_MOV={int(enable_mov)}")
    if enable_indirect is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_INDIRECT={int(enable_indirect)}")
    if enable_stack is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_STACK={int(enable_stack)}")
    if enable_call_ret is not None:
        settings.append(f"-Psm16_cpu_tb.ENABLE_CALL_RET={int(enable_call_ret)}")
    subprocess.run(
        [iverilog, "-g2012", "-s", "sm16_cpu_tb", *settings,
         "-o", compiled, *sources, source_root / "verification/tb/sm16_cpu_tb.sv"],
        cwd=ROOT, check=True,
    )
    return vvp, compiled


def main() -> None:
    output = ROOT / "build" / "sm16_cpu"
    output.mkdir(parents=True, exist_ok=True)
    simulations = {stalls: compile_bench(output, stalls) for stalls in (False, True)}
    scenarios = 0
    for name, image in fixtures().items():
        image_file = output / f"{name}.hex"
        write_loader_words(image_file, image)
        oracle = expected(image)
        profiles = [(), ("+stalls",)]
        if name == "memory_round_trip":
            profiles.append(("+stalls", "+reset_probe"))
        for profile in profiles:
            label = name + (" " + " ".join(profile) if profile else "")
            vvp, compiled = simulations["+stalls" in profile]
            result = subprocess.run(
                [vvp, compiled, f"+words={image_file.as_posix()}", *profile],
                cwd=ROOT, capture_output=True, text=True,
            )
            (output / f"{name}-{len(profile)}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            if result.returncode:
                raise AssertionError(f"{label}: simulation failed:\n{result.stdout}{result.stderr}")
            actual = parse_trace(result.stdout)
            if actual != oracle:
                for index, (observed, wanted) in enumerate(zip(actual[0], oracle[0])):
                    if observed != wanted:
                        raise AssertionError(f"{label}: event {index}: RTL {observed}; model {wanted}")
                raise AssertionError(
                    f"{label}: event count {len(actual[0])}/{len(oracle[0])}, "
                    f"accepted writes {actual[1]}/{oracle[1]}, terminal state {actual[2]}/{oracle[2]}"
                )
            if "+reset_probe" in profile and "RESET_OK" not in result.stdout.splitlines():
                raise AssertionError("reset probe did not complete")
            scenarios += 1
            print(f"PASS: {label} ({len(oracle[0])} events)", flush=True)
    print(f"PASS: {scenarios} SM-16 RTL/model scenarios")


if __name__ == "__main__":
    main()
