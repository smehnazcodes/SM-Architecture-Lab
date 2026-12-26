// Combinational RV32I decode/execute. A trap suppresses all architectural writes.
module rv32i_execute (
    input  logic [31:0] instruction, pc, lhs, rhs,
    output logic [31:0] next_pc, result, address, store_data, bad_address,
    output logic        rd_write, data_access, data_write, trap,
    output logic [3:0]  store_mask, cause
);
    rv_integer_execute #(.XLEN(32)) implementation (.*);
endmodule
