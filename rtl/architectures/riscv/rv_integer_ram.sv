// Word-oriented bus with little-endian byte enables and a full-address bounds check.
module rv_integer_ram #(
    parameter integer XLEN = 32,
    parameter integer RAM_BYTES = 16384,
    parameter INIT_FILE = ""
) (
    input logic clk, reset, req_valid,
    output logic req_ready,
    input logic [XLEN-1:0] req_address, req_store_data,
    input logic [XLEN/8-1:0] req_store_mask,
    output logic resp_valid, resp_error,
    output logic [XLEN-1:0] resp_data
);
    localparam integer LANES = XLEN/8;
    localparam integer LANE_BITS = $clog2(LANES);
    localparam integer INDEX_BITS = RAM_BYTES <= LANES ? 1 : $clog2(RAM_BYTES / LANES);
    logic [XLEN-1:0] words [0:RAM_BYTES / LANES - 1];

    initial begin
        if (RAM_BYTES < LANES || RAM_BYTES % LANES != 0)
            $fatal(1, "RAM_BYTES must be a positive multiple of the bus word in bytes");
        if (INIT_FILE != "")
            $readmemh(INIT_FILE, words);
    end

    assign req_ready = !reset && !resp_valid;
    always_ff @(posedge clk) begin
        if (reset) begin
            resp_valid <= 1'b0;
            resp_error <= 1'b0;
            resp_data <= '0;
        end else begin
            resp_valid <= req_ready && req_valid;
            if (req_ready && req_valid) begin
                resp_error <= req_address >= RAM_BYTES || req_address[LANE_BITS-1:0] != 0;
                if (req_address < RAM_BYTES && req_address[LANE_BITS-1:0] == 0) begin
                    if (req_store_mask == 0)
                        resp_data <= words[req_address[INDEX_BITS+LANE_BITS-1:LANE_BITS]];
                    else begin
                        for (integer lane = 0; lane < LANES; lane = lane + 1)
                            if (req_store_mask[lane])
                                words[req_address[INDEX_BITS+LANE_BITS-1:LANE_BITS]][8*lane +: 8] <=
                                    req_store_data[8*lane +: 8];
                    end
                end
            end
        end
    end
endmodule
