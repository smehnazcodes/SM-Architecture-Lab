# Common RTL

The width-parameterized mux, synchronous-reset load-enable register, ripple-carry adder, add/subtract unit, and ALU build on the [original one-bit cells](cells/README.md). WIDTH is positive and defaults to 8. These modules do not assume an address width or instruction format.

The ripple chain uses WIDTH stages and takes carry-out from its final stage. Subtraction keeps SM-8's no-borrow carry convention. The ALU preserves all eight internal selector values (three reserved values return zero and clear carry); Z reduces the entire result rather than an eight-bit-specific tree. The structural implementation is a reference, not a claim that ripple carry is optimal at larger widths.

Run the [primitive regression](../../verification/run_primitives.py) with Python and Icarus Verilog on PATH.
