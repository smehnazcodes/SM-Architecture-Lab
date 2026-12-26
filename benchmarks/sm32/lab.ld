OUTPUT_ARCH(riscv)
ENTRY(_start)
PHDRS { image PT_LOAD FLAGS(7); }
SECTIONS {
    . = 0;
    .text : { *(.text.start) *(.text .text.*) } :image
    .rodata : { *(.rodata .rodata.*) } :image
    .data : { *(.data .data.*) *(.sdata .sdata.*) } :image
    .bss (NOLOAD) : { *(.sbss .sbss.*) *(.bss .bss.*) *(COMMON) } :image
    ASSERT(. <= 0x4000, "SM-32 memory image exceeds 16 KiB")
}
