"""RV64I-specific directed tests plus the shared RV32I instruction families."""

from run_sm32 import Program, b, cases, compile_trace, flow, i, r, s, simulate, ROOT


def words() -> Program:
    p = Program(xlen=64).add(0x800000B7, rd=1, value=-0x80000000)
    p.add(i(-1, 0, 0, 2), rd=2, value=-1)
    p.add(i(63, 2, 1, 3), rd=3, value=1 << 63)
    p.add(i(0x43F, 3, 5, 4), rd=4, value=-1)
    p.add(i(63, 3, 5, 5), rd=5, value=1)
    p.add(i(63, 0, 0, 6), rd=6, value=63)
    p.add(r(0, 6, 5, 1, 10), rd=10, value=1 << 63)
    p.add(r(0, 6, 3, 5, 10), rd=10, value=1)
    p.add(r(0x20, 6, 3, 5, 10), rd=10, value=-1)
    p.add(i(-1, 1, 0, 7, 0x1B), rd=7, value=0x7FFFFFFF)
    p.add(i(31, 5, 1, 8, 0x1B), rd=8, value=-0x80000000)
    p.add(i(31, 8, 5, 9, 0x1B), rd=9, value=1)
    p.add(i(0x41F, 8, 5, 9, 0x1B), rd=9, value=-1)
    for funct7, rs1, rs2, funct3, expected in ((0, 7, 5, 0, -0x80000000),
                                               (0x20, 8, 5, 0, 0x7FFFFFFF),
                                               (0, 5, 6, 1, -0x80000000),
                                               (0, 8, 6, 5, 1),
                                               (0x20, 8, 6, 5, -1)):
        p.add((r(funct7, rs2, rs1, funct3, 10) & ~127) | 0x3B, rd=10, value=expected)
    p.add(0x80000597, rd=11, value=p.pc - 0x80000000)
    p.add(b(8, 1, 3, 4), next_pc=p.pc + 8).skip()  # signed high-half comparison
    return p.done()


def lanes() -> Program:
    p = Program(xlen=64).add(i(256, 0, 0, 1), rd=1, value=256)
    p.add(i(-2, 0, 0, 2), rd=2, value=-2)
    p.add(s(0, 2, 1, 3), address=256, lanes=255, data=0xFFFFFFFFFFFFFFFE)
    p.add(i(0, 1, 3, 3, 3), rd=3, value=-2, address=256)
    p.add(i(4, 1, 2, 4, 3), rd=4, value=-1, address=260)
    p.add(i(4, 1, 6, 5, 3), rd=5, value=0xFFFFFFFF, address=260)
    p.add(s(4, 0, 1, 2), address=260, lanes=0xF0)
    p.add(i(0, 1, 3, 6, 3), rd=6, value=0xFFFFFFFE, address=256)
    for lane in range(4, 8):
        p.add(s(lane, 2, 1, 0), address=256 + lane, lanes=1 << lane, data=0xFE << (8 * lane))
    p.add(i(0, 1, 3, 7, 3), rd=7, value=0xFEFEFEFEFFFFFFFE, address=256)
    return p.done()


def rv64_cases():
    out = {"word_and_full_width": words(), "eight_byte_lanes": lanes(),
           "ld_misaligned": Program(xlen=64).trap(i(4, 0, 3, 1, 3), 4, 4),
           "sd_misaligned": Program(xlen=64).trap(s(4, 0, 0, 3), 6, 4)}
    for tag, word in (("shiftw_bad", i(32, 0, 1, 1, 0x1B)),
                      ("op32_bad", (r(0, 0, 0, 4, 1) & ~127) | 0x3B)):
        out[tag] = Program(xlen=64).trap(word, 2, word)
    for write in (False, True):
        p = Program(xlen=64).add(i(1, 0, 0, 1), rd=1, value=1)
        p.add(i(32, 1, 1, 1), rd=1, value=1 << 32)
        p.trap(s(0, 0, 1, 3) if write else i(0, 1, 3, 0, 3), 7 if write else 5, 1 << 32)
        out["high_sd" if write else "high_ld_x0"] = p
    # These RV32 fixtures have identical results when no arithmetic widens.
    shared = ("backwards", "breakpoint", "ecall", "taken_bad_branch",
              "bad_jal", "bad_jalr", "fetch_fault_after_jump", "load_misaligned",
              "store_misaligned", "illegal_fence_i", "illegal_csr")
    base = cases()
    out.update({name: base[name] for name in shared})
    out["branches_jumps"] = flow(xlen=64)
    return out


def main():
    output = ROOT / "build/sm64"
    output.mkdir(parents=True, exist_ok=True)
    cases64 = rv64_cases()
    for stalls in (0, 1):
        vvp, executable = compile_trace(output, 64, stalls)
        for name, program in cases64.items():
            simulate(vvp, executable, output, f"{name}_{stalls}", program, program.image(), xlen=64)
    print(f"PASS: {2 * len(cases64)} SM-64 directed trace scenarios.")


if __name__ == "__main__":
    main()

