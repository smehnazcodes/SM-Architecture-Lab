"""Run a bare-metal lab ELF on the SM-32 or SM-64 SystemVerilog system."""

import argparse
import subprocess
from pathlib import Path

from run_sm32 import ROOT, compile_trace
from tools.assembler.rv32_elf import flat_image, word_hex


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    parser.add_argument("--xlen", type=int, choices=(32, 64), required=True)
    parser.add_argument("--stalls", action="store_true", help="exercise the delayed bus testbench")
    args = parser.parse_args()
    try:
        image = flat_image(args.elf.read_bytes(), xlen=args.xlen)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Could not load ELF: {error}\n")
    output = ROOT / "build" / "riscv_program" / f"rv{args.xlen}"
    output.mkdir(parents=True, exist_ok=True)
    beat = args.xlen // 8
    image_path = output / "program.hex"
    image_path.write_text(word_hex(image, beat=beat), encoding="ascii")
    vvp, executable = compile_trace(output, args.xlen, int(args.stalls))
    result = subprocess.run(
        [vvp, executable, f"+last_word={len(image) // beat - 1}", f"+image={image_path.as_posix()}"],
        cwd=ROOT, capture_output=True, text=True,
    )
    print(result.stdout, end="")
    if result.returncode:
        parser.exit(result.returncode, result.stderr)
    traps = [line.split()[1:] for line in result.stdout.splitlines() if line.startswith("T ")]
    if len(traps) != 1:
        parser.exit(2, "Expected one terminal trap.\n")
    cause, pc, value = [int(field, 16) for field in traps[0]]
    if cause == 3:
        print(f"Breakpoint at 0x{pc:0{args.xlen // 4}X}")
    else:
        parser.exit(1, f"Trap cause={cause}, pc=0x{pc:X}, value=0x{value:X}\n")


if __name__ == "__main__":
    main()

