window.DEMO_TRACES = [
  {
    "name": "SM-16 \u00b7 Subroutine return",
    "description": "Follow the return address from CALL to RET.",
    "steps": [
      {
        "pc": "0x0000",
        "encoding": "0x0052 0x000A",
        "next": "0x000A",
        "effect": "RAM[0x3FFE] \u2190 0x0004; SP \u2190 0x3FFE",
        "instruction": "CALL 0x000A"
      },
      {
        "pc": "0x000A",
        "encoding": "0x0053",
        "next": "0x0004",
        "effect": "SP \u2190 0x4000",
        "instruction": "RET"
      },
      {
        "pc": "0x0004",
        "encoding": "0x0010 0xBEEF",
        "next": "0x0008",
        "effect": "A \u2190 0xBEEF",
        "instruction": "LDI A, 0xBEEF"
      },
      {
        "pc": "0x0008",
        "encoding": "0x00FF",
        "next": "0x000A",
        "effect": "Processor halted",
        "instruction": "HALT"
      }
    ]
  },
  {
    "name": "SM-32 \u00b7 7 + 5",
    "description": "Watch two immediates become a sum in register a0 (x10).",
    "steps": [
      {
        "pc": "0x00000000",
        "encoding": "0x00700513",
        "next": "0x00000004",
        "effect": "x10 \u2190 0x00000007",
        "instruction": "ADDI a0, x0, 7"
      },
      {
        "pc": "0x00000004",
        "encoding": "0x00500593",
        "next": "0x00000008",
        "effect": "x11 \u2190 0x00000005",
        "instruction": "ADDI a1, x0, 5"
      },
      {
        "pc": "0x00000008",
        "encoding": "0x00B50533",
        "next": "0x0000000C",
        "effect": "x10 \u2190 0x0000000C",
        "instruction": "ADD a0, a0, a1"
      },
      {
        "pc": "0x0000000C",
        "encoding": "\u2014",
        "next": "\u2014",
        "effect": "Breakpoint (cause 3); trace ends",
        "instruction": "EBREAK"
      }
    ]
  },
  {
    "name": "SM-64 \u00b7 Byte lanes",
    "description": "Compare sign-extending LW with zero-extending LWU, then see which bytes the stores replace.",
    "steps": [
      {
        "pc": "0x0000000000000000",
        "encoding": "0x10000093",
        "next": "0x0000000000000004",
        "effect": "x1 \u2190 0x0000000000000100",
        "instruction": "ADDI x1, x0, 256"
      },
      {
        "pc": "0x0000000000000004",
        "encoding": "0xFFE00113",
        "next": "0x0000000000000008",
        "effect": "x2 \u2190 0xFFFFFFFFFFFFFFFE",
        "instruction": "ADDI x2, x0, -2"
      },
      {
        "pc": "0x0000000000000008",
        "encoding": "0x0020B023",
        "next": "0x000000000000000C",
        "effect": "Write at 0x0000000000000100; byte mask 0xFF; bus data 0xFFFFFFFFFFFFFFFE",
        "instruction": "SD x2, 0(x1)"
      },
      {
        "pc": "0x000000000000000C",
        "encoding": "0x0000B183",
        "next": "0x0000000000000010",
        "effect": "x3 \u2190 0xFFFFFFFFFFFFFFFE; Read at 0x0000000000000100",
        "instruction": "LD x3, 0(x1)"
      },
      {
        "pc": "0x0000000000000010",
        "encoding": "0x0040A203",
        "next": "0x0000000000000014",
        "effect": "x4 \u2190 0xFFFFFFFFFFFFFFFF; Read at 0x0000000000000104",
        "instruction": "LW x4, 4(x1)"
      },
      {
        "pc": "0x0000000000000014",
        "encoding": "0x0040E283",
        "next": "0x0000000000000018",
        "effect": "x5 \u2190 0x00000000FFFFFFFF; Read at 0x0000000000000104",
        "instruction": "LWU x5, 4(x1)"
      },
      {
        "pc": "0x0000000000000018",
        "encoding": "0x0000A223",
        "next": "0x000000000000001C",
        "effect": "Write at 0x0000000000000104; byte mask 0xF0; bus data 0x0000000000000000",
        "instruction": "SW x0, 4(x1)"
      },
      {
        "pc": "0x000000000000001C",
        "encoding": "0x0000B303",
        "next": "0x0000000000000020",
        "effect": "x6 \u2190 0x00000000FFFFFFFE; Read at 0x0000000000000100",
        "instruction": "LD x6, 0(x1)"
      },
      {
        "pc": "0x0000000000000020",
        "encoding": "0x00208223",
        "next": "0x0000000000000024",
        "effect": "Write at 0x0000000000000104; byte mask 0x10; bus data 0xFFFFFFFE00000000",
        "instruction": "SB x2, 4(x1)"
      },
      {
        "pc": "0x0000000000000024",
        "encoding": "0x002082A3",
        "next": "0x0000000000000028",
        "effect": "Write at 0x0000000000000105; byte mask 0x20; bus data 0xFFFFFE0000000000",
        "instruction": "SB x2, 5(x1)"
      },
      {
        "pc": "0x0000000000000028",
        "encoding": "0x00208323",
        "next": "0x000000000000002C",
        "effect": "Write at 0x0000000000000106; byte mask 0x40; bus data 0xFFFE000000000000",
        "instruction": "SB x2, 6(x1)"
      },
      {
        "pc": "0x000000000000002C",
        "encoding": "0x002083A3",
        "next": "0x0000000000000030",
        "effect": "Write at 0x0000000000000107; byte mask 0x80; bus data 0xFE00000000000000",
        "instruction": "SB x2, 7(x1)"
      },
      {
        "pc": "0x0000000000000030",
        "encoding": "0x0000B383",
        "next": "0x0000000000000034",
        "effect": "x7 \u2190 0xFEFEFEFEFFFFFFFE; Read at 0x0000000000000100",
        "instruction": "LD x7, 0(x1)"
      },
      {
        "pc": "0x0000000000000034",
        "encoding": "\u2014",
        "next": "\u2014",
        "effect": "Breakpoint (cause 3); trace ends",
        "instruction": "EBREAK"
      }
    ]
  }
];
