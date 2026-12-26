"""Load a static little-endian RISC-V ELF into the SM lab flat lab memory map."""

import argparse
import struct
from pathlib import Path

RAM_BYTES = 16384
ELF_HEADER = struct.Struct("<16sHHIIIIIHHHHHH")
PROGRAM_HEADER = struct.Struct("<IIIIIIII")
ELF64_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
PROGRAM64_HEADER = struct.Struct("<IIQQQQQQ")


def flat_image(elf: bytes, capacity: int = RAM_BYTES, *, xlen: int = 32) -> bytes:
    if xlen not in (32, 64):
        raise ValueError("XLEN must be 32 or 64")
    beat = xlen // 8
    header = ELF_HEADER if xlen == 32 else ELF64_HEADER
    program = PROGRAM_HEADER if xlen == 32 else PROGRAM64_HEADER
    if capacity < beat or capacity % beat or len(elf) < header.size:
        raise ValueError("invalid RAM capacity or truncated ELF header")
    ident, kind, machine, version, entry, phoff, _, flags, ehsize, phsize, count, *_ = header.unpack_from(elf)
    magic = b"\x7fELF" + bytes((1 if xlen == 32 else 2, 1, 1))
    if (ident[:7] != magic or kind != 2 or machine != 243 or version != 1
            or flags != 0 or entry != 0 or ehsize != header.size):
        raise ValueError(f"expected a static little-endian RV{xlen}I soft-float ELF executable with entry at byte zero")
    if phoff < ehsize or phsize != program.size or phoff + count * phsize > len(elf):
        raise ValueError("invalid program header table")
    image = bytearray(capacity)
    mappings = []
    entry_loaded = False
    for index in range(count):
        fields = program.unpack_from(elf, phoff + index * phsize)
        if xlen == 32:
            p_type, offset, address, physical, file_size, size, p_flags, _ = fields
        else:
            p_type, p_flags, offset, address, physical, file_size, size, _ = fields
        if p_type in (2, 3):
            raise ValueError("dynamic loading and ELF interpreters are not supported")
        if p_type != 1:
            continue
        if (address != physical or file_size > size or offset + file_size > len(elf)
                or address + size > capacity):
            raise ValueError("invalid or unmapped load segment")
        if not size:
            continue
        end = address + size
        if any(address < old_end and end > old_start for old_start, old_end in mappings):
            raise ValueError("overlapping load segments")
        image[address:address + file_size] = elf[offset:offset + file_size]
        mappings.append((address, end))
        entry_loaded |= address == 0 and file_size >= 4 and bool(p_flags & 1)
    if not entry_loaded:
        raise ValueError("reset address does not contain a file-backed executable instruction")
    top = (max(end for _, end in mappings) + beat - 1) & -beat
    return bytes(image[:top])


def word_hex(image: bytes, *, beat: int = 4) -> str:
    if beat not in (4, 8) or not image or len(image) % beat:
        raise ValueError("image must contain a nonempty sequence of complete words")
    return "".join(f"{int.from_bytes(image[i:i+beat], 'little'):0{2*beat}x}\n" for i in range(0, len(image), beat))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    parser.add_argument("-o", "--output", type=Path, required=True)
    parser.add_argument("--xlen", type=int, choices=(32, 64), default=32)
    args = parser.parse_args()
    try:
        if args.elf.resolve() == args.output.resolve() or (
            args.output.exists() and args.elf.samefile(args.output)
        ):
            raise ValueError("input and output must be different files")
        args.output.write_text(word_hex(flat_image(args.elf.read_bytes(), xlen=args.xlen), beat=args.xlen // 8), encoding="ascii")
    except (OSError, ValueError) as error:
        parser.exit(1, f"SM-32 ELF loader: {error}\n")


if __name__ == "__main__":
    main()
