module sm_mux #(
    parameter integer WIDTH = 8
) (
    input  wire [WIDTH-1:0] d0, d1,
    input  wire             select,
    output wire [WIDTH-1:0] y
);
    for (genvar bit_index = 0; bit_index < WIDTH; bit_index++) begin : bit_cell
        mux2 select_bit (.d0(d0[bit_index]), .d1(d1[bit_index]), .select(select), .y(y[bit_index]));
    end
endmodule
