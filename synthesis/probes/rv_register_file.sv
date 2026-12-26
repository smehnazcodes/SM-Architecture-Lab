// Isolated storage probe. Same-address read/write collisions are not exercised.
module rv_register_file #(
    parameter integer XLEN = 32,
    parameter bit REGISTERED_READ = 1'b0
) (
    input logic clk, write_enable,
    input logic [4:0] write_address, read_address_a, read_address_b,
    input logic [XLEN-1:0] write_data,
    output wire [XLEN-1:0] read_data_a, read_data_b
);
    logic [XLEN-1:0] registers [0:31];

    always_ff @(posedge clk) begin
        if (write_enable && write_address != 0)
            registers[write_address] <= write_data;
    end

    if (REGISTERED_READ) begin : synchronous_read
        logic [XLEN-1:0] word_a, word_b;
        logic zero_a, zero_b;
        always_ff @(posedge clk) begin
            word_a <= registers[read_address_a];
            word_b <= registers[read_address_b];
            zero_a <= read_address_a == 0;
            zero_b <= read_address_b == 0;
        end
        assign read_data_a = zero_a ? '0 : word_a;
        assign read_data_b = zero_b ? '0 : word_b;
    end else begin : asynchronous_read
        assign read_data_a = read_address_a == 0 ? '0 : registers[read_address_a];
        assign read_data_b = read_address_b == 0 ? '0 : registers[read_address_b];
    end
endmodule
