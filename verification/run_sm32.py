"""Directed architectural trace checks for the SM-32 RTL bring-up."""

import argparse
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.assembler.rv32_elf import flat_image, word_hex


def i(imm, rs1, funct3, rd, opcode=0x13):
    return ((imm & 0xFFF) << 20) | rs1 << 15 | funct3 << 12 | rd << 7 | opcode


def r(funct7, rs2, rs1, funct3, rd):
    return funct7 << 25 | rs2 << 20 | rs1 << 15 | funct3 << 12 | rd << 7 | 0x33


def s(imm, rs2, rs1, funct3):
    bits = imm & 0xFFF
    return (bits >> 5) << 25 | rs2 << 20 | rs1 << 15 | funct3 << 12 | (bits & 31) << 7 | 0x23


def b(offset, rs2, rs1, funct3):
    bits = offset & 0x1FFF
    return ((bits >> 12) << 31 | ((bits >> 5) & 63) << 25 | rs2 << 20 | rs1 << 15 |
            funct3 << 12 | ((bits >> 1) & 15) << 8 | ((bits >> 11) & 1) << 7 | 0x63)


def j(offset, rd):
    bits = offset & 0x1FFFFF
    return ((bits >> 20) << 31 | ((bits >> 1) & 1023) << 21 | ((bits >> 11) & 1) << 20 |
            ((bits >> 12) & 255) << 12 | rd << 7 | 0x6F)


def byte_mask(lanes: int) -> int:
    return sum(0xFF << (8 * lane) for lane in range(8) if (lanes >> lane) & 1)


@dataclass
class Program:
    xlen: int = 32
    words: list[int] = field(default_factory=list)
    events: list[tuple] = field(default_factory=list)
    stores: list[tuple] = field(default_factory=list)

    @property
    def pc(self):
        return len(self.words) * 4

    def add(self, word, *, rd=0, value=0, next_pc=None, address=None, lanes=0, data=0):
        pc = self.pc
        self.words.append(word)
        self.events.append(("R", pc, word, pc + 4 if next_pc is None else next_pc, rd, value & ((1 << self.xlen) - 1),
                            int(address is not None), address or 0, lanes, data & byte_mask(lanes)))
        if lanes:
            self.stores.append((address & -(self.xlen // 8), lanes, data & byte_mask(lanes)))
        return self

    def skip(self, word=0xFFF00073):
        self.words.append(word)
        return self

    def trap(self, word, cause, value=0):
        self.events.append(("T", cause, self.pc, value))
        if word is not None:
            self.words.append(word)
        return self

    def done(self):
        return self.trap(0x00100073, 3)

    def image(self):
        return b"".join(struct.pack("<I", word) for word in self.words)


def alu() -> Program:
    p = Program().add(i(-8, 0, 0, 1), rd=1, value=-8).add(i(3, 0, 0, 2), rd=2, value=3)
    for code, funct7, expected in (
        (0, 0, -5), (0, 0x20, -11), (1, 0, -64), (2, 0, 1), (3, 0, 0),
        (4, 0, 0xFFFFFFFB), (5, 0, 0x1FFFFFFF), (5, 0x20, -1),
        (6, 0, 0xFFFFFFFB), (7, 0, 0),
    ):
        p.add(r(funct7, 2, 1, code, 3), rd=3, value=expected)
    for code, immediate, expected in (
        (0, -1, -9), (1, 3, -64), (2, -1, 1), (3, -1, 1), (4, -1, 7),
        (5, 3, 0x1FFFFFFF), (5, 0x403, -1), (6, 3, 0xFFFFFFFB), (7, 3, 0),
    ):
        p.add(i(immediate, 1, code, 4), rd=4, value=expected)
    p.add(0x800002B7, rd=5, value=0x80000000)
    p.add(0xFFFFF317, rd=6, value=p.pc - 4096)
    p.add(i(42, 0, 0, 0)).add(i(1, 0, 0, 7), rd=7, value=1)
    p.add(0x0FF0000F)
    return p.done()


def flow(*, xlen=32) -> Program:
    p = Program(xlen=xlen).add(i(-1, 0, 0, 1), rd=1, value=-1).add(i(1, 0, 0, 2), rd=2, value=1)
    for code, rs1, rs2 in ((0, 2, 2), (1, 1, 2), (4, 1, 2), (5, 2, 1), (6, 2, 1), (7, 1, 2)):
        p.add(b(8, rs2, rs1, code), next_pc=p.pc + 8).skip()
    p.add(b(2, 2, 1, 0))  # Untaken, so the otherwise misaligned target is ignored.
    p.add(j(8, 3), rd=3, value=p.pc + 4, next_pc=p.pc + 8).skip()
    target = p.pc + 12
    p.add(i(target + 1, 0, 0, 4), rd=4, value=target + 1)
    p.add(i(0, 4, 0, 5, 0x67), rd=5, value=p.pc + 4, next_pc=target).skip()
    return p.done()


def backwards() -> Program:
    p = Program().add(i(2, 0, 0, 1), rd=1, value=2)
    decrement, branch = i(-1, 1, 0, 1), b(-4, 0, 1, 1)
    p.add(decrement, rd=1, value=1).add(branch, next_pc=4)
    p.events.extend([
        ("R", 4, decrement, 8, 1, 0, 0, 0, 0, 0),
        ("R", 8, branch, 12, 0, 0, 0, 0, 0, 0),
    ])
    return p.done()


def memory() -> Program:
    p = Program().add(i(256, 0, 0, 1), rd=1, value=256)
    p.add(0x80018137, rd=2, value=0x80018000).add(i(-1, 2, 0, 2), rd=2, value=0x80017FFF)
    p.add(s(0, 2, 1, 2), address=256, lanes=15, data=0x80017FFF)
    for offset, code, value in ((0, 0, -1), (0, 4, 255), (2, 1, -32767), (2, 5, 32769),
                                (0, 2, 0x80017FFF), (1, 4, 127), (2, 4, 1), (3, 4, 128)):
        p.add(i(offset, 1, code, 3, 3), rd=3, value=value, address=256 + offset)
    for offset, mask in ((0, 1), (1, 2), (2, 4), (3, 8)):
        p.add(s(offset, 2, 1, 0), address=256 + offset, lanes=mask, data=0xFF << (8 * offset))
    p.add(s(0, 2, 1, 1), address=256, lanes=3, data=0x7FFF)
    p.add(s(2, 2, 1, 1), address=258, lanes=12, data=0x7FFF0000)
    p.add(i(0, 1, 2, 4, 3), rd=4, value=0x7FFF7FFF, address=256)
    return p.done()


def smoke() -> Program:
    return (Program().add(0x00700513, rd=10, value=7).add(0x00500593, rd=11, value=5)
            .add(0x00B50533, rd=10, value=12).done())


def cases():
    out = {"alu": alu(), "branches_jumps": flow(), "backwards": backwards(), "memory_lanes": memory(),
           "breakpoint": Program().done(), "ecall": Program().trap(0x73, 8),
           "taken_bad_branch": Program().trap(b(2, 0, 0, 0), 0, 2),
           "bad_jal": Program().trap(j(2, 1), 0, 2),
           "bad_jalr": Program().trap(i(3, 0, 0, 1, 0x67), 0, 2)}
    for label, word in {"compressed": 1, "bad_branch": b(4, 0, 0, 2), "bad_jalr": i(0, 0, 1, 1, 0x67),
                        "bad_load": i(0, 0, 3, 1, 3), "bad_store": s(0, 0, 0, 3),
                        "bad_shift": i(0x20, 0, 1, 1), "multiply": r(1, 0, 0, 0, 1),
                        "fence_i": 0x100F, "csr": 0x30001073}.items():
        out[f"illegal_{label}"] = Program().trap(word, 2, word)
    out["fetch_fault_after_jump"] = (Program().add(j(16384, 1), rd=1, value=4, next_pc=16384)
                                      .skip())
    out["fetch_fault_after_jump"].events.append(("T", 1, 16384, 16384))
    out["load_misaligned"] = Program().trap(i(1, 0, 1, 1, 3), 4, 1)
    out["store_misaligned"] = Program().trap(s(2, 0, 0, 2), 6, 2)
    for write in (False, True):
        p = Program().add(0x800000B7, rd=1, value=0x80000000)
        p.trap(s(0, 0, 1, 0) if write else i(3, 1, 4, 0, 3), 7 if write else 5,
               0x80000000 if write else 0x80000003)
        out["high_store" if write else "high_load_x0"] = p
    p = Program().add(0x000040B7, rd=1, value=16384).add(i(-1, 0, 0, 2), rd=2, value=-1)
    p.add(s(-4, 2, 1, 2), address=16380, lanes=15, data=0xFFFFFFFF)
    p.add(i(-1, 1, 4, 3, 3), rd=3, value=255, address=16383)
    p.add(i(-4, 1, 2, 0, 3), address=16380).done()
    out["last_word_and_negative_offsets"] = p
    return out


def synthetic_elf(image: bytes) -> bytes:
    ident = b"\x7fELF\x01\x01\x01" + bytes(9)
    header = struct.pack("<16sHHIIIIIHHHHHH", ident, 2, 243, 1, 0, 52, 0, 0, 52, 32, 1, 0, 0, 0)
    segment = struct.pack("<8I", 1, 84, 0, 0, len(image), len(image) + 4, 5, 4)
    return header + segment + image


def check_loader(image: bytes) -> bytes:
    elf = synthetic_elf(image)
    flat = flat_image(elf)
    if flat != image + bytes(4):
        raise AssertionError("ELF load segment or BSS initialization mismatch")
    for malformed in (elf[:40], elf[:-1], elf[:18] + b"\x3e\0" + elf[20:],
                      elf[:36] + b"\x01\0\0\0" + elf[40:]):
        try:
            flat_image(malformed)
        except ValueError:
            continue
        raise AssertionError("malformed ELF was accepted")
    return flat


def simulate(vvp, executable, output, name, program, image, *, xlen=32):
    text_image = output / f"{name}.hex"
    beat = xlen // 8
    image += bytes(-len(image) % beat)
    text_image.write_text(word_hex(image, beat=beat), encoding="ascii")
    result = subprocess.run([vvp, executable, f"+last_word={len(image) // beat - 1}",
                             f"+image={text_image.as_posix()}"], cwd=ROOT, capture_output=True, text=True)
    (output / f"{name}.log").write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise AssertionError(f"{name}: simulation failed\n{result.stdout}{result.stderr}")
    events, stores = [], []
    for line in result.stdout.splitlines():
        if not line.startswith(("R ", "T ", "W ")):
            continue
        kind, *fields = line.split()
        values = [int(field, 16) for field in fields]
        if kind == "W":
            address, lanes, data = values
            stores.append((address, lanes, data & byte_mask(lanes)))
        else:
            if kind == "R":
                values[-1] &= byte_mask(values[-2])
            events.append((kind, *values))
    if events != program.events or stores != program.stores:
        for index, (actual, expected) in enumerate(zip(events, program.events)):
            if actual != expected:
                raise AssertionError(f"{name}: event {index}: RTL={actual!r}; expected={expected!r}")
        raise AssertionError(f"{name}: event counts or accepted stores differ: {events!r}, {stores!r}")
    print(f"PASS {name}: {len(events)} events, {len(stores)} accepted stores", flush=True)


def compile_trace(output, xlen, stalls):
    iverilog, vvp = shutil.which("iverilog"), shutil.which("vvp")
    if not iverilog or not vvp:
        raise SystemExit("Put iverilog and vvp on PATH.")
    arch = ROOT / "rtl/architectures/sm32"
    sources = sorted(arch.glob("*.sv"))
    sources += sorted((ROOT / "rtl/architectures/riscv").glob("*.sv"))
    sources += sorted((ROOT / "rtl/architectures/sm64").glob("*.sv"))
    sources += [ROOT / "synthesis/probes/rv_register_file.sv", ROOT / "verification/tb/sm32_tb.sv"]
    executable = output / f"sm{xlen}_{stalls}.vvp"
    subprocess.run([iverilog, "-g2012", "-s", "sm32_tb", f"-Psm32_tb.STALLS={stalls}",
                    f"-Psm32_tb.XLEN={xlen}", "-o", executable, *sources], cwd=ROOT, check=True)
    return vvp, executable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke-elf", type=Path, help="toolchain-linked ELF from benchmarks/sm32/smoke.S")
    args = parser.parse_args()
    output = ROOT / "build/sm32"
    output.mkdir(parents=True, exist_ok=True)
    test_cases = [(name, program, program.image()) for name, program in cases().items()]
    program = smoke()
    test_cases.append(("elf_fixture", program, check_loader(program.image())))
    if args.smoke_elf:
        test_cases.append(("toolchain_elf", program, flat_image(args.smoke_elf.read_bytes())))
    for stalls in (0, 1):
        vvp, executable = compile_trace(output, 32, stalls)
        for name, program, image in test_cases:
            simulate(vvp, executable, output, f"{name}_{stalls}", program, image)
    print(f"PASS: {2 * len(test_cases)} SM-32 directed trace scenarios.")


if __name__ == "__main__":
    main()

