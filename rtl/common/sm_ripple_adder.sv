module sm_ripple_adder #(
    parameter integer WIDTH = 8
) (
    input  wire [WIDTH-1:0] a, b,
    input  wire             carry_in,
    output wire [WIDTH-1:0] sum,
    output wire             carry_out
);
    wire [WIDTH:0] carry;

    assign carry[0] = carry_in;
    assign carry_out = carry[WIDTH];

    for (genvar bit_index = 0; bit_index < WIDTH; bit_index++) begin : bit_stage
        full_adder add_bit (
            .a(a[bit_index]), .b(b[bit_index]), .carry_in(carry[bit_index]),
            .sum(sum[bit_index]), .carry_out(carry[bit_index + 1])
        );
    end
endmodule
