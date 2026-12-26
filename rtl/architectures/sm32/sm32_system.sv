module sm32_system #(
    parameter integer RAM_BYTES = 16384,
    parameter INIT_FILE = ""
) (
    input logic clk, reset, start,
    output logic running, trapped, retire_valid,
    output logic [31:0] retire_pc, retire_instruction, retire_next_pc,
    output logic [4:0] retire_rd,
    output logic [31:0] retire_rd_data,
    output logic retire_mem_valid,
    output logic [31:0] retire_mem_address, retire_store_data,
    output logic [3:0] retire_store_mask,
    output logic trap_valid,
    output logic [3:0] trap_cause,
    output logic [31:0] trap_pc, trap_value
);
    wire req_valid, req_ready, resp_valid, resp_error;
    wire [31:0] req_address, req_store_data, resp_data;
    wire [3:0] req_store_mask;
    rv32i_core core (.*);
    rv32i_ram #(.RAM_BYTES(RAM_BYTES), .INIT_FILE(INIT_FILE)) memory (.*);
endmodule
