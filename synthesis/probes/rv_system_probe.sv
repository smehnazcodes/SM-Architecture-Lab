// Low-pin-count clock probe. Signature keeps retirement effects observable.
module rv_system_probe #(
    parameter integer XLEN = 32,
    parameter INIT_FILE = ""
) (
    input logic clk, reset, start,
    output wire running, trapped,
    output logic signature
);
    wire retire_valid, retire_mem_valid, trap_valid;
    wire [XLEN-1:0] retire_pc, retire_next_pc, retire_rd_data;
    wire [XLEN-1:0] retire_mem_address, retire_store_data, trap_pc, trap_value;
    wire [31:0] retire_instruction;
    wire [4:0] retire_rd;
    wire [XLEN/8-1:0] retire_store_mask;
    wire [3:0] trap_cause;

    if (XLEN == 32) begin : rv32
        sm32_system #(.RAM_BYTES(8192), .INIT_FILE(INIT_FILE)) system (.*);
    end else begin : rv64
        sm64_system #(.RAM_BYTES(8192), .INIT_FILE(INIT_FILE)) system (.*);
    end

    always_ff @(posedge clk) begin
        if (reset)
            signature <= 1'b0;
        else if (retire_valid)
            signature <= signature ^ (^{retire_pc, retire_next_pc, retire_rd_data, retire_instruction, retire_rd,
                                        retire_mem_valid, retire_mem_address, retire_store_data, retire_store_mask});
        else if (trap_valid)
            signature <= signature ^ (^{trap_pc, trap_value, trap_cause});
    end
endmodule
