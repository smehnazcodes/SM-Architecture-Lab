"""Instruction-level SM-16 v1 reference model; it does not model RTL cycles."""

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path


WORD_MASK = 0xFFFF
RAM_BYTES = 0x4000
STACK_BOTTOM = 0x3F00
STACK_TOP = 0x4000


class State(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    HALTED = "halted"
    FAULTED = "faulted"


@dataclass(frozen=True)
class Retirement:
    pc: int
    header: int
    extension: int | None
    next_pc: int
    a_write: int | None = None
    b_write: int | None = None
    z_write: int | None = None
    c_write: int | None = None
    memory_address: int | None = None
    memory_data: int | None = None
    halted: bool = False
    sp_write: int | None = None
    kind: str = field(default="retire", init=False)


@dataclass(frozen=True)
class Fault:
    pc: int
    cause: str
    bad_address: int | None
    kind: str = field(default="fault", init=False)


class UninitializedRead(RuntimeError):
    """The architecture leaves this read unspecified; the oracle cannot predict it."""


class AddressFault(Exception):
    def __init__(self, cause: str, address: int) -> None:
        super().__init__(cause, address)
        self.cause = cause
        self.address = address


class Machine:
    def __init__(
        self, *, enable_shl: bool = False, enable_cmp: bool = False, enable_mov: bool = False,
        enable_indirect: bool = False, enable_stack: bool = False, enable_call_ret: bool = False
    ) -> None:
        if enable_call_ret and not enable_stack:
            raise ValueError("--enable-call-ret requires --enable-stack")
        self.enable_call_ret = enable_call_ret
        self.enable_shl = enable_shl
        self.enable_cmp = enable_cmp
        self.enable_mov = enable_mov
        self.enable_indirect = enable_indirect
        self.enable_stack = enable_stack
        self._words: dict[int, int] = {}
        self.reset()

    def reset(self) -> None:
        self.a = self.b = self.z = self.c = self.pc = 0
        self.sp = STACK_TOP if self.enable_stack else 0
        self.state = State.IDLE
        self.fault: Fault | None = None

    def load_image(self, image: bytes) -> None:
        """Program consecutive words from zero without clearing the rest of RAM."""
        if self.state is State.RUNNING:
            raise RuntimeError("cannot program RAM while the CPU is running")
        if not image or len(image) % 2 or len(image) > RAM_BYTES:
            raise ValueError("image must be nonempty, even-sized, and at most 16384 bytes")
        for address in range(0, len(image), 2):
            self._words[address] = int.from_bytes(image[address:address + 2], "little")

    def start(self) -> bool:
        if self.state is not State.IDLE:
            return False
        self.state = State.RUNNING
        return True

    @staticmethod
    def _validate_address(address: int) -> None:
        if address & 1:
            raise AddressFault("misaligned_access", address)
        if not 0 <= address < RAM_BYTES:
            raise AddressFault("unmapped_access", address)

    def read_word(self, address: int) -> int:
        self._validate_address(address)
        if address not in self._words:
            raise UninitializedRead(f"uninitialized word at 0x{address:04X}")
        return self._words[address]

    def _fetch(self) -> int:
        word = self.read_word(self.pc)
        self.pc = (self.pc + 2) & WORD_MASK
        return word

    def _report_fault(self, pc: int, cause: str, bad_address: int | None) -> Fault:
        self.state = State.FAULTED
        self.fault = Fault(pc, cause, bad_address)
        return self.fault

    def step(self) -> Retirement | Fault:
        """Execute at most one instruction; return its retirement or terminal fault."""
        if self.state is not State.RUNNING:
            raise RuntimeError("step requires a running CPU")
        instruction_pc = self.pc
        extension = a_write = b_write = z_write = c_write = None
        memory_address = memory_data = sp_write = None
        halted = False
        try:
            header = self._fetch()
            # Decode full words, so a nonzero reserved byte is never masked away.
            if header in (0x10, 0x11, 0x30, 0x31, 0x32, 0x40, 0x41):
                extension = self._fetch()
                match header:
                    case 0x10:
                        a_write = extension
                    case 0x11:
                        b_write = extension
                    case 0x30 | 0x31 | 0x32:
                        taken = header == 0x30 or (header == 0x31 and self.z == 1) or (
                            header == 0x32 and self.z == 0
                        )
                        if taken:
                            self._validate_address(extension)
                            self.pc = extension
                    case 0x40:
                        a_write = self.read_word(extension)
                    case 0x41:
                        self._validate_address(extension)
                        memory_address, memory_data = extension, self.a
            elif header in (0x20, 0x21, 0x22, 0x23, 0x24):
                c_write = 0
                match header:
                    case 0x20:
                        total = self.a + self.b
                        a_write, c_write = total & WORD_MASK, int(total > WORD_MASK)
                    case 0x21:
                        a_write = (self.a - self.b) & WORD_MASK
                        c_write = int(self.a >= self.b)
                    case 0x22:
                        a_write = self.a & self.b
                    case 0x23:
                        a_write = self.a | self.b
                    case 0x24:
                        a_write = self.a ^ self.b
                z_write = int(a_write == 0)
            elif header == 0x25 and self.enable_shl:
                shifted = self.a * 2
                a_write = shifted & WORD_MASK
                z_write = int(a_write == 0)
                c_write = int(shifted > WORD_MASK)
            elif header == 0x26 and self.enable_cmp:
                z_write = int(self.a == self.b)
                c_write = int(self.a >= self.b)
            elif header == 0x14 and self.enable_mov:
                a_write = self.b
            elif header == 0x15 and self.enable_mov:
                b_write = self.a
            elif self.enable_indirect and header == 0x42:
                a_write = self.read_word(self.b)
            elif self.enable_indirect and header == 0x43:
                self._validate_address(self.b)
                memory_address, memory_data = self.b, self.a
            elif self.enable_stack and header == 0x50:
                address = self.sp - 2
                if address < STACK_BOTTOM:
                    raise AddressFault("stack_overflow", address)
                memory_address, memory_data, sp_write = address, self.a, address
            elif self.enable_stack and header == 0x51:
                if self.sp == STACK_TOP:
                    raise AddressFault("stack_underflow", self.sp)
                a_write, sp_write = self.read_word(self.sp), self.sp + 2
            elif self.enable_call_ret and header == 0x52:
                extension = self._fetch()
                self._validate_address(extension)
                address = self.sp - 2
                if address < STACK_BOTTOM:
                    raise AddressFault("stack_overflow", address)
                memory_address, memory_data, sp_write = address, self.pc, address
                self.pc = extension
            elif self.enable_call_ret and header == 0x53:
                if self.sp == STACK_TOP:
                    raise AddressFault("stack_underflow", self.sp)
                target = self.read_word(self.sp)
                self._validate_address(target)
                self.pc, sp_write = target, self.sp + 2
            elif header == 0xFF:
                halted = True
            elif header != 0x00:
                return self._report_fault(instruction_pc, "illegal_header", None)
        except AddressFault as fault:
            return self._report_fault(instruction_pc, fault.cause, fault.address)
        except UninitializedRead:
            # There is no architectural prediction, so leave the instruction unexecuted.
            self.pc = instruction_pc
            raise

        if a_write is not None:
            self.a = a_write
        if b_write is not None:
            self.b = b_write
        if z_write is not None:
            self.z, self.c = z_write, c_write
        if memory_address is not None:
            self._words[memory_address] = memory_data
        if sp_write is not None:
            self.sp = sp_write
        if halted:
            self.state = State.HALTED
        return Retirement(instruction_pc, header, extension, self.pc, a_write, b_write,
                          z_write, c_write, memory_address, memory_data, halted, sp_write)


def positive_limit(text: str) -> int:
    value = int(text)
    if value <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="raw SM-16 program image")
    parser.add_argument("--max-steps", type=positive_limit, default=10000)
    parser.add_argument("--enable-shl", action="store_true", help="accept the experimental SHL A instruction")
    parser.add_argument("--enable-cmp", action="store_true", help="accept the experimental CMP instruction")
    parser.add_argument("--enable-mov", action="store_true", help="accept experimental A/B register moves")
    parser.add_argument("--enable-indirect", action="store_true", help="accept experimental B-pointer accesses")
    parser.add_argument("--enable-stack", action="store_true", help="accept experimental PUSH A and POP A")
    parser.add_argument("--enable-call-ret", action="store_true", help="accept CALL and RET (requires stack)")
    args = parser.parse_args()
    if args.enable_call_ret and not args.enable_stack:
        parser.error("--enable-call-ret requires --enable-stack")
    machine = Machine(enable_shl=args.enable_shl, enable_cmp=args.enable_cmp,
                      enable_mov=args.enable_mov, enable_indirect=args.enable_indirect, enable_stack=args.enable_stack,
                      enable_call_ret=args.enable_call_ret)
    try:
        machine.load_image(args.image.read_bytes())
        machine.start()
        for _ in range(args.max_steps):
            event = machine.step()
            fields = asdict(event)
            if isinstance(event, Retirement) and event.sp_write is None:
                del fields["sp_write"]
            print(json.dumps(fields))
            if isinstance(event, Fault):
                raise SystemExit(1)
            if event.halted:
                return
    except (OSError, ValueError, UninitializedRead) as error:
        parser.exit(2, f"SM-16 model: {error}\n")
    print(f"SM-16 model: step limit ({args.max_steps}) reached", file=sys.stderr)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
