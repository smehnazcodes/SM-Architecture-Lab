# SM-16 v1 RTL

[sm16_system](sm16_system.sv) is the synthesizable top with the on-chip RAM. [sm16_cpu](sm16_cpu.sv) exposes the single-outstanding bus separately so a different memory controller or a verification bridge can respond with stalls. [sm16_ram](sm16_ram.sv) maps byte addresses to 8,192 word rows and never clears its array on reset. See the [v1 specification](../../../docs/architecture/sm16-v1.md).

- Assert synchronous reset before programming. Drive an aligned byte address and the corresponding little-endian word on the loader port. Accept on a rising edge with both `program_valid` and `program_ready`, then wait for `program_done` and sample `program_error`. Whole-image validation and byte-to-word conversion belong to the loader host.
- Start on a rising edge with `start` and `start_ready`. Programming wins a simultaneous Idle request. Explicitly deassert start after acceptance; reaching HALT or a fault requires reset before starting again. Programming while stopped is allowed without implicitly restarting execution.
- The external bus accepts on `req_valid && req_ready`; a response must follow on a later edge. Read and write completions carry `resp_valid` and a two-bit code: 0 OK, 1 misaligned, 2 unmapped. An external memory controller must flush pending responses on reset. Committed stores are not rolled back.
- Sample retirement fields when `retire_valid` is high and ignore unqualified fields. `retire_value` is the register write value, qualified by `retire_a_we` or `retire_b_we`. The memory write fields describe the accepted store, not an additional write. A fault is signaled separately; cause 3 is an illegal header, for which the bad-address field is not meaningful.

Run `python verification/run_sm16_cpu.py` from the lab root with Icarus tools on PATH. See the [integration results](../../../verification/m3-results.md) for coverage and limitations.

The optional [SHL configuration](../../../docs/architecture/sm16-shl.md) is disabled by default. The archived v1 sources remain the feature comparison reference.

The optional [CMP configuration](../../../docs/architecture/sm16-cmp.md) is enabled independently and preserves both operands while updating flags.

The optional [MOV configuration](../../../docs/architecture/sm16-mov.md) adds register-to-register copies and leaves Z/C unchanged.

The optional [indirect configuration](../../../docs/architecture/sm16-indirect.md) reuses the word load/store path with B as a byte pointer.

The optional [data stack](../../../docs/architecture/sm16-stack.md) adds a bounded stack pointer, PUSH A, POP A, and explicit stack fault qualifiers.

The optional [CALL/RET configuration](../../../docs/architecture/sm16-call.md) requires the stack and reuses its word transfers for return addresses.
