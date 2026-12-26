module rv32i_core (
    input logic clk, reset, start,
    output logic running, trapped,
    output logic req_valid,
    input logic req_ready,
    output logic [31:0] req_address, req_store_data,
    output logic [3:0] req_store_mask,
    input logic resp_valid, resp_error,
    input logic [31:0] resp_data,
    output logic retire_valid,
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
    rv_integer_core #(.XLEN(32)) implementation (.*);
endmodule
