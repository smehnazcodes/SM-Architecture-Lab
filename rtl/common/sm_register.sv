module sm_register #(
    parameter integer WIDTH = 8
) (
    input  wire             clk, reset, load,
    input  wire [WIDTH-1:0] data_in,
    output wire [WIDTH-1:0] data_out
);
    wire [WIDTH-1:0] next_data;

    sm_mux #(.WIDTH(WIDTH)) select_data (
        .d0(data_out), .d1(data_in), .select(load), .y(next_data)
    );

    for (genvar bit_index = 0; bit_index < WIDTH; bit_index++) begin : bit_cell
        d_flip_flop store_bit (.clk(clk), .reset(reset), .d(next_data[bit_index]), .q(data_out[bit_index]));
    end
endmodule
