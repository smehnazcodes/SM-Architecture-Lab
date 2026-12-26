"""SM-16 v1 golden assembler fixtures and independent model behavior tests."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reference.sm16_model import Fault, Machine, Retirement, State, UninitializedRead
from tools.assembler.sm16asm import AssemblyError, assemble


ROOT = Path(__file__).resolve().parents[1]


def raw(*words: int) -> bytes:
    return b"".join(word.to_bytes(2, "little") for word in words)


def boot(image: bytes) -> Machine:
    machine = Machine()
    machine.load_image(image)
    machine.start()
    return machine


class AssemblerTests(unittest.TestCase):
    def test_all_instructions_match_golden_bytes(self):
        source = """
            nop
            ldi a, 0x1234
            LDI B, 0b101011
            ADD
            SUB
            AND
            OR
            XOR
            JMP 0x0100
            JZ 0X3FFE
            JNZ 26
            LDA 0x0200
            STA 0x0300
            HALT ; end
        """
        expected = bytes.fromhex(
            "00 00 10 00 34 12 11 00 2B 00 20 00 21 00 22 00 23 00 24 00 "
            "30 00 00 01 31 00 FE 3F 32 00 1A 00 40 00 00 02 41 00 00 03 FF 00"
        )
        self.assertEqual(assemble(source), expected)

    def test_labels_are_case_insensitive_byte_offsets(self):
        source = "start: JMP fAr\n" + "NOP\n" * 127 + "Far: JMP Start\n"
        image = assemble(source)
        self.assertEqual(image[:4], bytes.fromhex("30 00 02 01"))
        self.assertEqual(image[0x0102:], bytes.fromhex("30 00 00 00"))

    def test_bad_source_diagnostics(self):
        cases = {
            "; comment": "no instructions",
            "NOP\nHALT extra": "line 2: HALT takes no operands",
            "x: NOP\nX: HALT": "line 2: duplicate label",
            "JMP Missing": "line 1: undefined label",
            "LDA 0x4000": "outside implemented RAM",
            "STA 0x3FFF": "not word-aligned",
            "LDI B, 0x10000": "outside 0..65535",
            "LDI B, -1": "expected a decimal",
            "LDI C, 0": "expected LDI",
            "LDI A 1": "expected LDI",
            "LDI A, 1, 2": "expected a decimal",
            "JZ": "expected JZ",
            "1bad: HALT": "invalid label",
            "\u00df: HALT": "invalid label",
            "LDB 0": "unknown instruction",
        }
        for source, diagnostic in cases.items():
            with self.subTest(source=source), self.assertRaisesRegex(AssemblyError, diagnostic):
                assemble(source)

    def test_image_size_boundary(self):
        full = "NOP\n" * 8191 + "last: HALT\n"
        self.assertEqual(len(assemble(full)), 0x4000)
        with self.assertRaisesRegex(AssemblyError, "exceeds"):
            assemble(full + "NOP\n")


class ModelTests(unittest.TestCase):
    def test_alu_flags_and_unmodified_b(self):
        machine = boot(raw(0x10, 0xFFFF, 0x11, 1, 0x20, 0x21, 0x22,
                           0x11, 0x8000, 0x23, 0x24, 0x21, 0x20, 0xFF))
        machine.step()
        machine.step()
        expected = [(0, 1, 1), (0xFFFF, 0, 0), (1, 0, 0), None,
                    (0x8001, 0, 0), (1, 0, 0), (0x8001, 0, 0), (1, 0, 1)]
        for result in expected:
            event = machine.step()
            if result is None:
                self.assertEqual((event.b_write, event.z_write, event.c_write), (0x8000, None, None))
            else:
                self.assertEqual((event.a_write, event.z_write, event.c_write), result)
                self.assertEqual((machine.a, machine.z, machine.c), result)
        self.assertEqual(machine.b, 0x8000)
        self.assertTrue(machine.step().halted)
        self.assertEqual(machine.state, State.HALTED)
        self.assertFalse(machine.start())

    def test_equal_subtraction_sets_zero_and_no_borrow(self):
        machine = boot(raw(0x21, 0xFF))
        self.assertEqual(machine.step(), Retirement(0, 0x21, None, 2, a_write=0, z_write=1, c_write=1))

    def test_branch_taken_and_untaken(self):
        machine = boot(raw(0x31, 0xFFFF, 0x32, 10, 0x0100, 0x21,
                           0x32, 0x4000, 0x31, 22, 0x0100, 0xFF))
        self.assertEqual(machine.step(), Retirement(0, 0x31, 0xFFFF, 4))
        self.assertEqual(machine.step().next_pc, 10)
        machine.step()
        self.assertEqual(machine.step(), Retirement(12, 0x32, 0x4000, 16))
        self.assertEqual(machine.step().next_pc, 22)
        self.assertTrue(machine.step().halted)

    def test_store_load_flags_and_reset_preserve_ram(self):
        machine = boot(raw(0x21, 0x10, 0xBEEF, 0x41, 0x3FFE, 0x10, 0, 0x40, 0x3FFE, 0xFF))
        machine.step()
        machine.step()
        self.assertEqual(machine.step(), Retirement(6, 0x41, 0x3FFE, 10, memory_address=0x3FFE, memory_data=0xBEEF))
        machine.step()
        self.assertEqual(machine.step(), Retirement(14, 0x40, 0x3FFE, 18, a_write=0xBEEF))
        self.assertEqual((machine.z, machine.c), (1, 1))
        machine.step()
        machine.reset()
        self.assertEqual((machine.pc, machine.a, machine.b, machine.z, machine.c), (0, 0, 0, 0, 0))
        self.assertEqual(machine.state, State.IDLE)
        self.assertEqual(machine.read_word(0x3FFE), 0xBEEF)

    def test_stored_words_can_be_executed(self):
        machine = boot(raw(0x10, 0xFF, 0x41, 12, 0x30, 12))
        self.assertEqual(machine.step().a_write, 0xFF)
        self.assertEqual(machine.step().memory_address, 12)
        self.assertEqual(machine.step().next_pc, 12)
        self.assertEqual(machine.step(), Retirement(12, 0xFF, None, 14, halted=True))

    def test_address_faults_do_not_commit(self):
        for opcode in (0x30, 0x32, 0x40, 0x41):
            for address, cause in ((0xFFFF, "misaligned_access"), (0x4000, "unmapped_access")):
                with self.subTest(opcode=opcode, address=address):
                    machine = boot(raw(0x10, 0xBEEF, opcode, address))
                    machine.step()
                    self.assertEqual(machine.step(), Fault(4, cause, address))
                    self.assertEqual((machine.a, machine.pc, machine.state), (0xBEEF, 8, State.FAULTED))
                    self.assertEqual(machine.read_word(0), 0x10)
                    self.assertFalse(machine.start())
                    with self.assertRaises(RuntimeError):
                        machine.step()
                    machine.reset()
                    self.assertIsNone(machine.fault)
                    self.assertTrue(machine.start())

    def test_reserved_headers_fault_without_extension(self):
        for header in (0x0110, 0xFFFF, 0x0012):
            with self.subTest(header=header):
                machine = boot(raw(header))
                self.assertEqual(machine.step(), Fault(0, "illegal_header", None))
                self.assertEqual(machine.pc, 2)

    def test_header_and_extension_bounds_faults(self):
        for final_header, pc in ((0x00, 0x4000), (0x10, 0x3FFE)):
            with self.subTest(final_header=final_header):
                padding = b"\x00" * (0x3FFE - 4)
                machine = boot(raw(0x30, 0x3FFE) + padding + raw(final_header))
                machine.step()
                if final_header == 0:
                    self.assertEqual(machine.step().next_pc, 0x4000)
                self.assertEqual(machine.step(), Fault(pc, "unmapped_access", 0x4000))
                self.assertEqual(machine.pc, 0x4000)

    def test_uninitialized_read_is_not_a_cpu_fault(self):
        for image in (raw(0x10), raw(0x40, 0x0100)):
            machine = boot(image)
            with self.assertRaises(UninitializedRead):
                machine.step()
            self.assertIsNone(machine.fault)
            self.assertEqual((machine.state, machine.pc), (State.RUNNING, 0))

    def test_loader_rejection_preserves_initialized_words(self):
        machine = Machine()
        machine.load_image(raw(0x00, 0xFF))
        for image in (b"", b"\xff", bytes(0x4002)):
            with self.subTest(length=len(image)), self.assertRaises(ValueError):
                machine.load_image(image)
        self.assertEqual(machine.read_word(2), 0xFF)
        machine.start()
        with self.assertRaises(RuntimeError):
            machine.load_image(raw(0xFF))
        self.assertEqual(machine.read_word(0), 0x00)


class CliTests(unittest.TestCase):
    def test_assembler_to_model_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "program.bin"
            subprocess.run(
                [sys.executable, ROOT / "tools/assembler/sm16asm.py",
                 ROOT / "benchmarks/sm16/memory_round_trip.asm", "-o", image],
                check=True, capture_output=True,
            )
            self.assertEqual(image.read_bytes(), bytes.fromhex("10 00 EF BE 41 00 FE 3F 10 00 00 00 40 00 FE 3F FF 00"))
            result = subprocess.run(
                [sys.executable, ROOT / "verification/reference/sm16_model.py", image],
                check=True, capture_output=True, text=True,
            )
            events = [json.loads(line) for line in result.stdout.splitlines()]
            self.assertEqual([event["pc"] for event in events], [0, 4, 8, 12, 16])
            self.assertEqual(events[1]["memory_data"], 0xBEEF)
            self.assertEqual(events[3]["a_write"], 0xBEEF)
            self.assertTrue(events[-1]["halted"])

    def test_model_cli_fault_and_step_limit(self):
        model = ROOT / "verification/reference/sm16_model.py"
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "program.bin"
            image.write_bytes(raw(0x0100))
            fault = subprocess.run([sys.executable, model, image], capture_output=True, text=True)
            self.assertEqual(fault.returncode, 1)
            self.assertEqual(json.loads(fault.stdout), {"kind": "fault", "pc": 0, "cause": "illegal_header", "bad_address": None})
            image.write_bytes(raw(0x30, 0))
            limited = subprocess.run([sys.executable, model, image, "--max-steps", "2"], capture_output=True, text=True)
            self.assertEqual(limited.returncode, 2)
            self.assertEqual(len(limited.stdout.splitlines()), 2)
            self.assertIn("step limit", limited.stderr)

    def test_invalid_assembly_does_not_replace_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source, image = Path(temp) / "bad.asm", Path(temp) / "existing.bin"
            source.write_text("JMP nope", encoding="utf-8")
            image.write_bytes(b"existing")
            result = subprocess.run(
                [sys.executable, ROOT / "tools/assembler/sm16asm.py", source, "-o", image],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("undefined label", result.stderr)
            self.assertEqual(image.read_bytes(), b"existing")


if __name__ == "__main__":
    unittest.main()

