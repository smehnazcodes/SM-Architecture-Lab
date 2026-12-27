"""Convert verified RTL retirement logs into the offline demo's data."""
import argparse
import json
from pathlib import Path


RV32 = ("ADDI a0, x0, 7", "ADDI a1, x0, 5", "ADD a0, a0, a1", "EBREAK")
RV64 = (
    "ADDI x1, x0, 256", "ADDI x2, x0, -2", "SD x2, 0(x1)",
    "LD x3, 0(x1)", "LW x4, 4(x1)", "LWU x5, 4(x1)", "SW x0, 4(x1)",
    "LD x6, 0(x1)", "SB x2, 4(x1)", "SB x2, 5(x1)", "SB x2, 6(x1)",
    "SB x2, 7(x1)", "LD x7, 0(x1)", "EBREAK",
)
SM16 = ("CALL 0x000A", "RET", "LDI A, 0xBEEF", "HALT")


def hex_value(value):
    return "0x" + value.upper()


def riscv_rows(path):
    for line in path.read_text().splitlines():
        kind, *fields = line.split()
        if kind == "R":
            pc, word, following, rd, data, memory, address, mask, bus_data = fields
            effect = []
            if int(rd, 16):
                effect.append(f"x{int(rd, 16)} ← {hex_value(data)}")
            if memory == "1":
                if int(mask, 16):
                    effect.append(
                        f"Write at {hex_value(address)}; byte mask {hex_value(mask)}; "
                        f"bus data {hex_value(bus_data)}"
                    )
                else:
                    effect.append(f"Read at {hex_value(address)}")
            yield [hex_value(pc), hex_value(word), hex_value(following), "; ".join(effect)]
        elif kind == "T":
            cause, pc, _ = fields
            if cause != "3":
                raise ValueError(f"Unexpected trap in {path}: {line}")
            yield [hex_value(pc), "—", "—", "Breakpoint (cause 3); trace ends"]


def stack_rows(path):
    rows = []
    for line in path.read_text().splitlines():
        kind, *fields = line.split()
        if kind == "R":
            (pc, word, extended, extension, following, write_a, _, data,
             _, _, _, store, address, store_data, halt) = fields
            encoding = hex_value(word)
            if extended == "1":
                encoding += " " + hex_value(extension)
            effect = []
            if write_a == "1":
                effect.append(f"A ← {hex_value(data)}")
            if store == "1":
                effect.append(f"RAM[{hex_value(address)}] ← {hex_value(store_data)}")
            if halt == "1":
                effect.append("Processor halted")
            rows.append([hex_value(pc), encoding, hex_value(following), "; ".join(effect)])
        elif kind == "P":
            rows[-1][-1] = "; ".join(filter(None, (rows[-1][-1], f"SP ← {hex_value(fields[0])}")))
    return rows


def build(root):
    build_dir = root / "build"
    cases = (
        ("SM-16 · Subroutine return", "Follow the return address from CALL to RET.",
         SM16, stack_rows(build_dir / "sm16_call/single_call.log")),
        ("SM-32 · 7 + 5", "Watch two immediates become a sum in register a0 (x10).",
         RV32, riscv_rows(build_dir / "sm32/elf_fixture_0.log")),
        ("SM-64 · Byte lanes", "Compare sign-extending LW with zero-extending LWU, "
         "then see which bytes the stores replace.",
         RV64, riscv_rows(build_dir / "sm64/eight_byte_lanes_0.log")),
    )
    return [
        {"name": name, "description": description,
         "steps": [dict(zip(("pc", "encoding", "next", "effect"), row), instruction=instruction)
                   for instruction, row in zip(instructions, rows, strict=True)]}
        for name, description, instructions, rows in cases
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("traces.js"))
    args = parser.parse_args()
    payload = json.dumps(build(args.root), ensure_ascii=True, indent=2)
    args.output.write_text(f"window.DEMO_TRACES = {payload};\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
