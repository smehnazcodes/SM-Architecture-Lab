module rv_integer_core #(parameter integer XLEN = 32) (
    input logic clk, reset, start,
    output logic running, trapped,
    output logic req_valid,
    input logic req_ready,
    output logic [XLEN-1:0] req_address, req_store_data,
    output logic [XLEN/8-1:0] req_store_mask,
    input logic resp_valid, resp_error,
    input logic [XLEN-1:0] resp_data,
    output logic retire_valid,
    output logic [XLEN-1:0] retire_pc, retire_next_pc,
    output logic [31:0] retire_instruction,
    output logic [4:0] retire_rd,
    output logic [XLEN-1:0] retire_rd_data,
    output logic retire_mem_valid,
    output logic [XLEN-1:0] retire_mem_address, retire_store_data,
    output logic [XLEN/8-1:0] retire_store_mask,
    output logic trap_valid,
    output logic [3:0] trap_cause,
    output logic [XLEN-1:0] trap_pc, trap_value
);
    localparam integer LANE_BITS = $clog2(XLEN/8);
    typedef enum logic [3:0] {IDLE, FETCH, FETCH_WAIT, READ_OPERANDS, EXECUTE,
                             DATA_REQUEST, DATA_WAIT, TRAPPED} state_t;
    state_t state, next_state;
    logic [31:0] instruction;
    logic [XLEN-1:0] pc, lhs, rhs, fetched_word;
    logic [XLEN-1:0] exec_next_pc, exec_result, exec_address, store_data, exec_bad_address;
    logic [XLEN/8-1:0] store_mask;
    logic [3:0] exec_cause;
    logic rd_write, data_access, data_write, exec_trap;
    logic commit, commit_trap, register_write;
    logic [XLEN-1:0] write_value, load_value, shifted_read, fault_value;
    logic [3:0] fault_cause;

    rv_register_file #(.XLEN(XLEN), .REGISTERED_READ(1'b1)) regfile (
        .clk(clk), .write_enable(register_write), .write_address(instruction[11:7]),
        .read_address_a(instruction[19:15]), .read_address_b(instruction[24:20]),
        .write_data(write_value), .read_data_a(lhs), .read_data_b(rhs)
    );
    rv_integer_execute #(.XLEN(XLEN)) execute (
        .instruction(instruction), .pc(pc), .lhs(lhs), .rhs(rhs), .next_pc(exec_next_pc),
        .result(exec_result), .address(exec_address), .store_data(store_data),
        .bad_address(exec_bad_address), .rd_write(rd_write), .data_access(data_access),
        .data_write(data_write), .trap(exec_trap), .store_mask(store_mask), .cause(exec_cause)
    );

    assign running = state != IDLE && state != TRAPPED;
    assign trapped = state == TRAPPED;
    assign req_valid = !reset && (state == FETCH || state == DATA_REQUEST);
    assign req_address = state == DATA_REQUEST ? {exec_address[XLEN-1:LANE_BITS], {LANE_BITS{1'b0}}} :
                         {pc[XLEN-1:LANE_BITS], {LANE_BITS{1'b0}}};
    assign req_store_data = state == DATA_REQUEST && data_write ? store_data : '0;
    assign req_store_mask = state == DATA_REQUEST && data_write ? store_mask : '0;
    assign register_write = !reset && commit && rd_write && instruction[11:7] != 0;

    assign fetched_word = resp_data >> {pc[LANE_BITS-1:0], 3'b0};
    assign shifted_read = resp_data >> {exec_address[LANE_BITS-1:0], 3'b0};
    always @* begin
        case (instruction[14:12])
            3'h0: load_value = {{(XLEN-8){shifted_read[7]}}, shifted_read[7:0]};
            3'h1: load_value = {{(XLEN-16){shifted_read[15]}}, shifted_read[15:0]};
            3'h4: load_value = {{(XLEN-8){1'b0}}, shifted_read[7:0]};
            3'h5: load_value = {{(XLEN-16){1'b0}}, shifted_read[15:0]};
            3'h2: load_value = {{(XLEN-32){shifted_read[31]}}, shifted_read[31:0]};
            3'h6: load_value = {{(XLEN-32){1'b0}}, shifted_read[31:0]};
            default: load_value = resp_data;
        endcase
    end

    always @* begin
        next_state = state;
        commit = 1'b0;
        commit_trap = 1'b0;
        write_value = exec_result;
        fault_cause = '0;
        fault_value = '0;

        if (!reset) begin
            case (state)
                IDLE: if (start) next_state = FETCH;
                FETCH: if (req_ready) next_state = FETCH_WAIT;
                FETCH_WAIT: if (resp_valid) begin
                    if (resp_error) begin
                        commit_trap = 1'b1;
                        fault_cause = 4'd1;
                        fault_value = pc;
                    end else
                        next_state = READ_OPERANDS;
                end
                READ_OPERANDS: next_state = EXECUTE;
                EXECUTE: begin
                    if (exec_trap) begin
                        commit_trap = 1'b1;
                        fault_cause = exec_cause;
                        fault_value = exec_bad_address;
                    end else if (data_access)
                        next_state = DATA_REQUEST;
                    else begin
                        commit = 1'b1;
                        next_state = FETCH;
                    end
                end
                DATA_REQUEST: if (req_ready) next_state = DATA_WAIT;
                DATA_WAIT: if (resp_valid) begin
                    if (resp_error) begin
                        commit_trap = 1'b1;
                        fault_cause = data_write ? 4'd7 : 4'd5;
                        fault_value = exec_address;
                    end else begin
                        commit = 1'b1;
                        write_value = load_value;
                        next_state = FETCH;
                    end
                end
                TRAPPED: ;
                default: next_state = TRAPPED;
            endcase
            if (commit_trap)
                next_state = TRAPPED;
        end
    end

    always_ff @(posedge clk) begin
        if (reset) begin
            state <= IDLE;
            pc <= '0;
            instruction <= '0;
            retire_valid <= 1'b0;
            retire_pc <= '0;
            retire_instruction <= '0;
            retire_next_pc <= '0;
            retire_rd <= '0;
            retire_rd_data <= '0;
            retire_mem_valid <= 1'b0;
            retire_mem_address <= '0;
            retire_store_data <= '0;
            retire_store_mask <= '0;
            trap_valid <= 1'b0;
            trap_cause <= '0;
            trap_pc <= '0;
            trap_value <= '0;
        end else begin
            state <= next_state;
            retire_valid <= commit;
            trap_valid <= commit_trap;
            if (state == FETCH_WAIT && resp_valid && !resp_error)
                instruction <= fetched_word[31:0];
            if (commit) begin
                pc <= exec_next_pc;
                retire_pc <= pc;
                retire_instruction <= instruction;
                retire_next_pc <= exec_next_pc;
                retire_rd <= register_write ? instruction[11:7] : 5'd0;
                retire_rd_data <= register_write ? write_value : '0;
                retire_mem_valid <= data_access;
                retire_mem_address <= data_access ? exec_address : '0;
                retire_store_data <= data_write ? store_data : '0;
                retire_store_mask <= data_write ? store_mask : '0;
            end
            if (commit_trap) begin
                trap_cause <= fault_cause;
                trap_pc <= pc;
                trap_value <= fault_value;
            end
        end
    end
endmodule
