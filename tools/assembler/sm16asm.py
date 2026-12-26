"""Assemble SM-16 v1 source into its raw little-endian program image."""

import argparse
import re
from pathlib import Path


RAM_BYTES = 0x4000
SIMPLE = {"NOP": 0x00, "ADD": 0x20, "SUB": 0x21, "AND": 0x22,
          "OR": 0x23, "XOR": 0x24, "HALT": 0xFF}
ADDRESS = {"JMP": 0x30, "JZ": 0x31, "JNZ": 0x32, "LDA": 0x40, "STA": 0x41, "CALL": 0x52}
SYMBOL = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*")
NUMBER = re.compile(r"0x[0-9a-f]+|0b[01]+|[0-9]+", re.IGNORECASE)


class AssemblyError(ValueError):
    """An invalid SM-16 assembly source line or image."""


def literal(text: str) -> int:
    if not NUMBER.fullmatch(text):
        raise ValueError(f"expected a decimal, 0x hex, or 0b binary literal; got {text!r}")
    value = int(text, 0 if text.lower().startswith(("0x", "0b")) else 10)
    if not 0 <= value <= 0xFFFF:
        raise ValueError(f"value {text!r} is outside 0..65535")
    return value


def word_address(target: int) -> int:
    if target & 1:
        raise ValueError(f"address 0x{target:04X} is not word-aligned")
    if target >= RAM_BYTES:
        raise ValueError(f"address 0x{target:04X} is outside implemented RAM")
    return target


def encode(
    line: str, *, enable_shl: bool, enable_cmp: bool, enable_mov: bool, enable_indirect: bool, enable_stack: bool, enable_call_ret: bool
) -> tuple[int, int | str | None]:
    fields = line.split(maxsplit=1)
    mnemonic = fields[0].upper()
    operand = fields[1] if len(fields) == 2 else ""
    if mnemonic == "SHL" and enable_shl:
        if operand.upper() != "A":
            raise ValueError("expected SHL A")
        return 0x25, None
    if mnemonic == "CMP" and enable_cmp:
        if operand:
            raise ValueError("CMP takes no operands")
        return 0x26, None
    if mnemonic == "MOV" and enable_mov:
        destination, comma, source = operand.upper().partition(",")
        registers = (destination.strip(), source.strip())
        if comma and registers == ("A", "B"):
            return 0x14, None
        if comma and registers == ("B", "A"):
            return 0x15, None
        raise ValueError("expected MOV A, B or MOV B, A")
    if mnemonic in ("PUSH", "POP") and enable_stack:
        if operand.upper() != "A":
            raise ValueError(f"expected {mnemonic} A")
        return (0x50 if mnemonic == "PUSH" else 0x51), None
    if mnemonic == "RET" and enable_call_ret:
        if operand:
            raise ValueError("RET takes no operands")
        return 0x53, None
    if mnemonic == "CALL" and not enable_call_ret:
        raise ValueError("CALL requires --enable-call-ret")
    if mnemonic in SIMPLE:
        if operand:
            raise ValueError(f"{mnemonic} takes no operands")
        return SIMPLE[mnemonic], None
    if mnemonic == "LDI":
        register, comma, value = operand.partition(",")
        register = register.strip().upper()
        if not comma or register not in ("A", "B"):
            raise ValueError("expected LDI A, <imm16> or LDI B, <imm16>")
        return (0x10 if register == "A" else 0x11), literal(value.strip())
    if mnemonic in ADDRESS:
        if mnemonic in ("LDA", "STA") and re.fullmatch(r"\[\s*B\s*\]", operand, re.IGNORECASE):
            if not enable_indirect:
                raise ValueError("indirect addressing requires --enable-indirect")
            return (0x42 if mnemonic == "LDA" else 0x43), None
        if not operand:
            raise ValueError(f"expected {mnemonic} <address or label>")
        target = operand.upper() if SYMBOL.fullmatch(operand) else word_address(literal(operand))
        return ADDRESS[mnemonic], target
    raise ValueError(f"unknown instruction {mnemonic!r}")


def assemble(
    source: str, *, enable_shl: bool = False, enable_cmp: bool = False, enable_mov: bool = False,
    enable_indirect: bool = False, enable_stack: bool = False, enable_call_ret: bool = False
) -> bytes:
    """Resolve labels as byte addresses and serialize each word low byte first."""
    if enable_call_ret and not enable_stack:
        raise AssemblyError("--enable-call-ret requires --enable-stack")
    image = bytearray()
    labels: dict[str, int] = {}
    fixups: list[tuple[int, str, int]] = []
    for line_number, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.partition(";")[0].strip()
        if not line:
            continue
        try:
            if ":" in line:
                name, _, line = line.partition(":")
                name, line = name.strip(), line.strip()
                if not SYMBOL.fullmatch(name):
                    raise ValueError(f"invalid label {name!r}")
                name = name.upper()
                if name in labels:
                    raise ValueError(f"duplicate label {name!r}")
                labels[name] = word_address(len(image))
                if not line:
                    continue

            opcode, operand = encode(line, enable_shl=enable_shl, enable_cmp=enable_cmp,
                                     enable_mov=enable_mov, enable_indirect=enable_indirect, enable_stack=enable_stack,
                                     enable_call_ret=enable_call_ret)
            image.extend(opcode.to_bytes(2, "little"))
            if isinstance(operand, str):
                fixups.append((len(image), operand, line_number))
                operand = 0
            if operand is not None:
                image.extend(operand.to_bytes(2, "little"))
            if len(image) > RAM_BYTES:
                raise ValueError(f"program exceeds {RAM_BYTES} bytes of implemented RAM")
        except ValueError as error:
            raise AssemblyError(f"line {line_number}: {error}") from None

    if not image:
        raise AssemblyError("program contains no instructions")
    for offset, label, line_number in fixups:
        if label not in labels:
            raise AssemblyError(f"line {line_number}: undefined label {label!r}")
        image[offset:offset + 2] = labels[label].to_bytes(2, "little")
    return bytes(image)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="UTF-8 assembly source")
    parser.add_argument("-o", "--output", required=True, type=Path, help="raw program image")
    parser.add_argument("--enable-shl", action="store_true", help="allow the experimental SHL A instruction")
    parser.add_argument("--enable-cmp", action="store_true", help="allow the experimental CMP instruction")
    parser.add_argument("--enable-mov", action="store_true", help="allow experimental A/B register moves")
    parser.add_argument("--enable-indirect", action="store_true", help="allow experimental LDA [B] and STA [B]")
    parser.add_argument("--enable-stack", action="store_true", help="allow experimental PUSH A and POP A")
    parser.add_argument("--enable-call-ret", action="store_true", help="allow experimental CALL and RET (requires stack)")
    args = parser.parse_args()
    try:
        if args.source.resolve() == args.output.resolve() or (
            args.output.exists() and args.source.samefile(args.output)
        ):
            raise ValueError("source and output must be different files")
        image = assemble(args.source.read_text(encoding="utf-8-sig"),
                         enable_shl=args.enable_shl, enable_cmp=args.enable_cmp,
                         enable_mov=args.enable_mov, enable_indirect=args.enable_indirect, enable_stack=args.enable_stack,
                         enable_call_ret=args.enable_call_ret)
        args.output.write_bytes(image)
    except (ValueError, OSError) as error:
        parser.exit(1, f"SM-16 assembler: {error}\n")


if __name__ == "__main__":
    main()

