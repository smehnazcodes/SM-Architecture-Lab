module sm16_system #(
    parameter bit ENABLE_SHL = 1'b0,
    parameter bit ENABLE_CMP = 1'b0,
    parameter bit ENABLE_MOV = 1'b0,
    parameter bit ENABLE_INDIRECT = 1'b0,
    parameter bit ENABLE_STACK = 1'b0,
    parameter bit ENABLE_CALL_RET = 1'b0
) (
    input  logic        clk, reset, start,
    output logic        start_ready, running, halted, faulted,
    input  logic        program_valid,
    input  logic [15:0] program_address, program_data,
    output logic        program_ready, program_done,
    output logic [1:0]  program_error,

    output logic [15:0] pc, a, b, sp,
    output logic        z, c,
    output logic        retire_valid, retire_has_extension, retire_halt,
    output logic [15:0] retire_pc, retire_header, retire_extension, retire_next_pc,
    output logic        retire_a_we, retire_b_we, retire_flags_we, retire_memory_we,
    output logic [15:0] retire_value, retire_memory_address, retire_memory_data,
    output logic        retire_z, retire_c, retire_sp_we,
    output logic [15:0] retire_sp,
    output logic        fault_valid,
    output logic [1:0]  fault_cause, stack_fault,
    output logic [15:0] fault_pc, fault_address
);
    logic req_valid, req_write, req_ready, resp_valid;
    logic [15:0] req_address, req_data, resp_data;
    logic [1:0] resp_error;

    sm16_cpu #(.ENABLE_SHL(ENABLE_SHL), .ENABLE_CMP(ENABLE_CMP), .ENABLE_MOV(ENABLE_MOV),
               .ENABLE_INDIRECT(ENABLE_INDIRECT), .ENABLE_STACK(ENABLE_STACK), .ENABLE_CALL_RET(ENABLE_CALL_RET)) cpu (.*);
    sm16_ram memory (.*);
endmodule
