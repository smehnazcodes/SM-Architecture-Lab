"""Compile the lab workload and compare RV32I/RV64I RTL against Unicorn."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from run_sm32 import ROOT, byte_mask, compile_trace
from tools.assembler.rv32_elf import flat_image, word_hex


def compile_elf(zig: Path, xlen: int, output: Path) -> bytes:
    elf = output / f"rv{xlen}.elf"
    subprocess.run(
        [zig, "cc", "-target", f"riscv{xlen}-freestanding", f"-mcpu=generic_rv{xlen}-m-a-f-d-c",
         f"-mabi={'ilp32' if xlen == 32 else 'lp64'}", "-nostdlib", "-static",
         "-T", ROOT / "benchmarks/sm32/lab.ld", ROOT / "benchmarks/riscv/differential.S", "-o", elf],
        cwd=ROOT, check=True,
    )
    return elf.read_bytes()


def oracle(image: bytes, xlen: int):
    import unicorn as uc
    from unicorn import riscv_const as rv

    cpu = uc.Uc(uc.UC_ARCH_RISCV, uc.UC_MODE_RISCV32 if xlen == 32 else uc.UC_MODE_RISCV64)
    cpu.mem_map(0, 16384)
    cpu.mem_write(0, image)
    regs = [getattr(rv, f"UC_RISCV_REG_X{index}") for index in range(32)]
    transfers = []

    def memory_hook(_cpu, access, address, size, value, _context):
        is_write = access == uc.UC_MEM_WRITE
        mask = (1 << (8 * size)) - 1
        transfers.append((is_write, address, size, value & mask if is_write else 0))

    cpu.hook_add(uc.UC_HOOK_MEM_READ | uc.UC_HOOK_MEM_WRITE, memory_hook)
    observations = []
    previous = None
    terminal = None

    def instruction_hook(machine, pc, size, _context):
        nonlocal previous, terminal
        if previous is not None:
            observations.append((*previous, pc, [machine.reg_read(reg) for reg in regs], list(transfers)))
        transfers.clear()
        if size != 4:
            raise AssertionError(f"unexpected compressed instruction at 0x{pc:x}")
        instruction = int.from_bytes(machine.mem_read(pc, 4), "little")
        if instruction == 0x00100073:  # EBREAK is a lab completion boundary, not retired.
            if machine.reg_read(regs[10]) != 12:
                raise AssertionError("the independent workload did not complete all 12 iterations")
            terminal = (3, pc, 0)
            machine.emu_stop()
        previous = (pc, instruction)

    cpu.hook_add(uc.UC_HOOK_CODE, instruction_hook)
    try:
        cpu.emu_start(0, 16384, count=1000)
    except uc.UcError as error:
        raise RuntimeError(f"RV{xlen} reference stopped after {previous!r}") from error
    if terminal is None:
        raise AssertionError(f"RV{xlen}: reference did not reach its breakpoint; last instruction {previous!r}")
    return observations, terminal

def compare(trace: str, expected, expected_trap, xlen):
    published = {0: 0}  # Nonzero registers in the RTL are unspecified until written.
    retirements = []
    traps = []
    actual_stores = []
    for line in trace.splitlines():
        if line.startswith(("R ", "W ", "T ")):
            tag, *fields = line.split()
            row = tuple(int(field, 16) for field in fields)
            {"R": retirements, "W": actual_stores, "T": traps}[tag].append(row)
    if len(retirements) != len(expected) or traps != [expected_trap]:
        raise AssertionError(f"RV{xlen}: retirement count or terminal breakpoint differs")
    expected_stores = []
    for rtl, reference in zip(retirements, expected):
        pc, instruction, next_pc, rd, value, mem, address, lanes, store = rtl
        want_pc, want_instruction, want_next_pc, registers, transfers = reference
        if (pc, instruction, next_pc) != (want_pc, want_instruction, want_next_pc):
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: control-flow trace differs")
        if rd:
            published[rd] = value
        if any(registers[index] != value for index, value in published.items()):
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: integer register state differs")
        # Integer register destinations are the low rd field, other formats have no rd.
        writes_rd = (instruction & 127) in (0x03, 0x13, 0x17, 0x1B, 0x33, 0x37, 0x3B, 0x67, 0x6F)
        if rd != (((instruction >> 7) & 31) if writes_rd else 0):
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: register write-enable differs")
        if not transfers:
            if mem or lanes:
                raise AssertionError(f"RV{xlen} PC 0x{pc:x}: unexpected memory effect")
            continue
        if len(transfers) != 1 or not mem:
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: memory transfer count differs")
        is_write, want_address, size, datum = transfers[0]
        if address != want_address:
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: effective address differs")
        beat = xlen // 8
        lane = want_address % beat
        want_mask = ((1 << size) - 1) << lane if is_write else 0
        if lanes != want_mask or (store & byte_mask(lanes)) != (datum << (lane * 8) if is_write else 0):
            raise AssertionError(f"RV{xlen} PC 0x{pc:x}: memory lanes or store data differ")
        if is_write:
            expected_stores.append((want_address - lane, want_mask, datum << (lane * 8)))
    observed_stores = [(address, mask, data & byte_mask(mask)) for address, mask, data in actual_stores]
    if observed_stores != expected_stores:
        raise AssertionError(f"RV{xlen}: accepted bus stores differ from the reference")
    return len(expected_stores)


def main():
    import unicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zig", type=Path, required=True, help="executable from the pinned ziglang package")
    args = parser.parse_args()
    zig = args.zig.resolve()
    output = ROOT / "build/riscv_differential"
    output.mkdir(parents=True, exist_ok=True)
    report = {"zig": subprocess.check_output([zig, "version"], text=True).strip(),
              "unicorn": unicorn.__version__, "runs": []}
    for xlen in (32, 64):
        elf = compile_elf(zig, xlen, output)
        image = flat_image(elf, xlen=xlen)
        expected, trap = oracle(image, xlen)
        beat = xlen // 8
        hex_file = output / f"rv{xlen}.hex"
        hex_file.write_text(word_hex(image, beat=beat), encoding="ascii")
        for stalls in (0, 1):
            vvp, executable = compile_trace(output, xlen, stalls)
            result = subprocess.run(
                [vvp, executable, f"+last_word={len(image) // beat - 1}", f"+image={hex_file.as_posix()}"],
                cwd=ROOT, capture_output=True, text=True,
            )
            (output / f"rv{xlen}_{stalls}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
            if result.returncode:
                raise AssertionError(result.stdout + result.stderr)
            stores = compare(result.stdout, expected, trap, xlen)
            row = {"xlen": xlen, "stalls": bool(stalls), "retired": len(expected), "stores": stores,
                   "image_sha256": hashlib.sha256(image).hexdigest(), "breakpoint_pc": trap[1]}
            report["runs"].append(row)
            print(f"PASS RV{xlen} stalls={stalls}: {len(expected)} retirements, {stores} stores", flush=True)
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
