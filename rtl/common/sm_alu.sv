module sm_alu #(
    parameter integer WIDTH = 8
) (
    input  wire [WIDTH-1:0] a, b,
    // SM-8 internal ALU selector, not an instruction encoding.
    input  wire [2:0]       op,
    output wire [WIDTH-1:0] result,
    output wire             zero, carry
);
    wire [WIDTH-1:0] arithmetic_result;
    wire arithmetic_carry, logic_selected, arithmetic_selected;
    wire upper_unused, xor_enabled;

    sm_add_sub #(.WIDTH(WIDTH)) arithmetic (
        .a(a), .b(b), .subtract(op[0]), .result(arithmetic_result), .carry_out(arithmetic_carry)
    );

    or_gate decode_logic (.a(op[2]), .b(op[1]), .y(logic_selected));
    not_gate decode_arithmetic (.a(logic_selected), .y(arithmetic_selected));
    and_gate select_carry (.a(arithmetic_carry), .b(arithmetic_selected), .y(carry));

    // With the high selector bit set, only 100 enables XOR.
    or_gate decode_upper_unused (.a(op[1]), .b(op[0]), .y(upper_unused));
    not_gate decode_xor (.a(upper_unused), .y(xor_enabled));

    for (genvar bit_index = 0; bit_index < WIDTH; bit_index++) begin : result_bit
        wire and_bit, or_bit, xor_bit;
        wire and_or_bit, lower_result, upper_result;

        and_gate bit_and (.a(a[bit_index]), .b(b[bit_index]), .y(and_bit));
        or_gate bit_or (.a(a[bit_index]), .b(b[bit_index]), .y(or_bit));
        xor_gate bit_xor (.a(a[bit_index]), .b(b[bit_index]), .y(xor_bit));
        mux2 select_and_or (.d0(and_bit), .d1(or_bit), .select(op[0]), .y(and_or_bit));
        mux2 select_lower (
            .d0(arithmetic_result[bit_index]), .d1(and_or_bit), .select(op[1]), .y(lower_result)
        );
        and_gate mask_xor (.a(xor_bit), .b(xor_enabled), .y(upper_result));
        mux2 select_result (.d0(lower_result), .d1(upper_result), .select(op[2]), .y(result[bit_index]));
    end

    assign zero = ~|result;
endmodule
