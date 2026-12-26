module sm_add_sub #(
    parameter integer WIDTH = 8
) (
    input  wire [WIDTH-1:0] a, b,
    input  wire             subtract,
    output wire [WIDTH-1:0] result,
    output wire             carry_out
);
    wire [WIDTH-1:0] adder_b;

    for (genvar bit_index = 0; bit_index < WIDTH; bit_index++) begin : operand_stage
        xor_gate select_b (.a(b[bit_index]), .b(subtract), .y(adder_b[bit_index]));
    end

    // In subtraction mode, A + (~B) + 1 sets carry_out when there is no borrow.
    sm_ripple_adder #(.WIDTH(WIDTH)) adder (
        .a(a), .b(adder_b), .carry_in(subtract), .sum(result), .carry_out(carry_out)
    );
endmodule
