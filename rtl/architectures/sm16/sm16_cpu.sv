module sm16_cpu #(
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

    output logic        req_valid, req_write,
    output logic [15:0] req_address, req_data,
    input  logic        req_ready, resp_valid,
    input  logic [1:0]  resp_error,
    input  logic [15:0] resp_data,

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
    typedef enum logic [3:0] {
        IDLE, FETCH_HEADER, WAIT_HEADER, DECODE, FETCH_EXTENSION, WAIT_EXTENSION,
        EXECUTE, REQUEST_DATA, WAIT_DATA, HALTED, FAULTED
    } state_t;
    typedef enum logic [3:0] {
        INVALID, NOP, LDI_A, LDI_B, ARITHMETIC, JMP, JZ, JNZ, LDA, STA, HALT, SHIFT_LEFT, COMPARE, MOVE_TO_A, MOVE_TO_B
    } operation_t;

    state_t state, next_state;
    operation_t decoded_op, operation;
    logic [15:0] instruction_pc, header, extension;
    logic [2:0] decoded_alu, alu_op;
    logic decoded_extension, decoded_indirect, decoded_stack, decoded_subroutine;
    logic has_extension, take_branch, indirect, stack_transfer, subroutine;
    logic is_call, is_return;
    logic [15:0] target_address, store_value;
    logic [15:0] data_address, stack_address, next_sp;
    logic pending, owner_program, accepted, responded, cpu_response, cpu_request;
    logic commit, commit_a, commit_b, commit_flags, commit_memory, commit_halt, commit_sp;
    logic [15:0] commit_value, commit_next_pc, alu_value;
    logic alu_z, alu_c, flag_z_in, flag_c_in;
    logic shift_left;
    logic [15:0] shift_value;
    logic [1:0] target_error, exception, stack_exception;
    logic [15:0] exception_address;
    localparam logic [1:0] ILLEGAL_HEADER = 2'd3;
    localparam logic [1:0] STACK_OVERFLOW = 2'd1, STACK_UNDERFLOW = 2'd2;
    localparam logic [15:0] STACK_BOTTOM = 16'h3f00, STACK_TOP = 16'h4000;

    sm_alu #(.WIDTH(16)) alu (
        .a(a), .b(b), .op(alu_op), .result(alu_value), .zero(alu_z), .carry(alu_c)
    );
    sm_register #(.WIDTH(16)) reg_a (
        .clk(clk), .reset(reset), .load(commit_a), .data_in(commit_value), .data_out(a)
    );
    sm_register #(.WIDTH(16)) reg_b (
        .clk(clk), .reset(reset), .load(commit_b), .data_in(commit_value), .data_out(b)
    );
    sm_register #(.WIDTH(2)) flags (
        .clk(clk), .reset(reset), .load(commit_flags), .data_in({flag_z_in, flag_c_in}), .data_out({z, c})
    );
    sm16_address_check check_target (.address(target_address), .error(target_error));

    assign shift_left = ENABLE_SHL && operation == SHIFT_LEFT;
    assign shift_value = {a[14:0], 1'b0};
    assign flag_z_in = shift_left ? (shift_value == 16'd0) : alu_z;
    assign flag_c_in = shift_left ? a[15] : alu_c;

    assign faulted = state == FAULTED;
    assign halted = state == HALTED;
    assign running = state != IDLE && !halted && !faulted;

    assign start_ready = !reset && state == IDLE && !pending && !program_valid;
    assign program_ready = !reset && !running && !pending && req_ready;
    assign program_done = responded && owner_program;
    assign program_error = program_done ? resp_error : 2'd0;
    assign responded = !reset && pending && resp_valid;
    assign cpu_response = responded && !owner_program;
    assign cpu_request = state == FETCH_HEADER || state == FETCH_EXTENSION || state == REQUEST_DATA;
    assign req_valid = !reset && !pending && (running ? cpu_request : program_valid);
    assign req_write = running ? state == REQUEST_DATA && operation == STA : 1'b1;
    assign stack_address = operation == STA ? sp - 16'd2 : sp;
    assign next_sp = operation == STA ? stack_address : sp + 16'd2;
    assign data_address = (ENABLE_STACK && stack_transfer) ? stack_address :
                          ((ENABLE_INDIRECT && indirect) ? b : extension);
    assign req_address = running ? (state == REQUEST_DATA ? data_address : pc) : program_address;
    assign is_call = ENABLE_STACK && ENABLE_CALL_RET && subroutine && operation == STA;
    assign is_return = ENABLE_STACK && ENABLE_CALL_RET && subroutine && operation == LDA;
    assign target_address = is_return ? resp_data : extension;
    assign store_value = is_call ? pc : a;
    assign req_data = running ? store_value : program_data;
    assign accepted = req_valid && req_ready;

    // Decode the whole header; reserved upper bits must not be ignored.
    always_comb begin
        decoded_alu = 3'd0;
        decoded_indirect = 1'b0;
        decoded_stack = 1'b0;
        decoded_subroutine = 1'b0;
        case (header)
            16'h0000: decoded_op = NOP;
            16'h0010: decoded_op = LDI_A;
            16'h0011: decoded_op = LDI_B;
            16'h0014: begin
                if (ENABLE_MOV)
                    decoded_op = MOVE_TO_A;
                else
                    decoded_op = INVALID;
            end
            16'h0015: begin
                if (ENABLE_MOV)
                    decoded_op = MOVE_TO_B;
                else
                    decoded_op = INVALID;
            end
            16'h0020, 16'h0021, 16'h0022, 16'h0023, 16'h0024: begin
                decoded_op = ARITHMETIC;
                decoded_alu = header[2:0];
            end
            16'h0025: begin
                if (ENABLE_SHL)
                    decoded_op = SHIFT_LEFT;
                else
                    decoded_op = INVALID;
            end
            16'h0026: begin
                if (ENABLE_CMP) begin
                    decoded_op = COMPARE;
                    decoded_alu = 3'd1; // Reuse SUB to compute Z and no-borrow C.
                end else
                    decoded_op = INVALID;
            end
            16'h0030: decoded_op = JMP;
            16'h0031: decoded_op = JZ;
            16'h0032: decoded_op = JNZ;
            16'h0040: decoded_op = LDA;
            16'h0041: decoded_op = STA;
            16'h0042, 16'h0043: begin
                if (ENABLE_INDIRECT) begin
                    decoded_indirect = 1'b1;
                    if (header[0])
                        decoded_op = STA;
                    else
                        decoded_op = LDA;
                end else
                    decoded_op = INVALID;
            end
            16'h0050, 16'h0051: begin
                if (ENABLE_STACK) begin
                    decoded_stack = 1'b1;
                    if (header[0])
                        decoded_op = LDA;
                    else
                        decoded_op = STA;
                end else
                    decoded_op = INVALID;
            end
            16'h0052, 16'h0053: begin
                if (ENABLE_STACK && ENABLE_CALL_RET) begin
                    decoded_stack = 1'b1;
                    decoded_subroutine = 1'b1;
                    if (header[0])
                        decoded_op = LDA;
                    else
                        decoded_op = STA;
                end else
                    decoded_op = INVALID;
            end
            16'h00ff: decoded_op = HALT;
            default: decoded_op = INVALID;
        endcase
        case (decoded_op)
            LDI_A, LDI_B, JMP, JZ, JNZ: decoded_extension = 1'b1;
            LDA: decoded_extension = !decoded_indirect && !decoded_stack;
            STA: decoded_extension = (!decoded_indirect && !decoded_stack) || decoded_subroutine;
            default: decoded_extension = 1'b0;
        endcase
    end

    always_comb begin
        next_state = state;
        commit = 1'b0;
        commit_a = 1'b0;
        commit_b = 1'b0;
        commit_flags = 1'b0;
        commit_memory = 1'b0;
        commit_sp = 1'b0;
        commit_halt = 1'b0;
        commit_value = extension;
        commit_next_pc = pc;
        exception = 2'd0;
        stack_exception = 2'd0;
        exception_address = '0;

        if (!reset) begin
            case (state)
                IDLE: if (start && start_ready) next_state = FETCH_HEADER;
                FETCH_HEADER: if (accepted) next_state = WAIT_HEADER;
                WAIT_HEADER, WAIT_EXTENSION: if (cpu_response) begin
                    exception = resp_error;
                    exception_address = pc;
                    if (state == WAIT_HEADER)
                        next_state = DECODE;
                    else
                        next_state = EXECUTE;
                end
                DECODE: begin
                    if (decoded_op == INVALID)
                        exception = ILLEGAL_HEADER;
                    else if (decoded_extension)
                        next_state = FETCH_EXTENSION;
                    else
                        next_state = EXECUTE;
                end
                FETCH_EXTENSION: if (accepted) next_state = WAIT_EXTENSION;
                EXECUTE: begin
                    case (operation)
                        LDA, STA: begin
                            if (is_call && target_error != 0) begin
                                exception = target_error;
                                exception_address = extension;
                            end else if (ENABLE_STACK && stack_transfer && operation == STA && sp == STACK_BOTTOM) begin
                                stack_exception = STACK_OVERFLOW;
                                exception_address = stack_address;
                            end else if (ENABLE_STACK && stack_transfer && operation == LDA && sp == STACK_TOP) begin
                                stack_exception = STACK_UNDERFLOW;
                                exception_address = stack_address;
                            end else
                                next_state = REQUEST_DATA;
                        end
                        default: begin
                            if (take_branch && target_error != 0) begin
                                exception = target_error;
                                exception_address = extension;
                            end else begin
                                commit = 1'b1;
                                commit_a = operation == LDI_A || operation == ARITHMETIC || shift_left ||
                                           (ENABLE_MOV && operation == MOVE_TO_A);
                                commit_b = operation == LDI_B || (ENABLE_MOV && operation == MOVE_TO_B);
                                commit_flags = operation == ARITHMETIC || shift_left || (ENABLE_CMP && operation == COMPARE);
                                commit_halt = operation == HALT;
                                if (operation == ARITHMETIC)
                                    commit_value = alu_value;
                                else if (shift_left)
                                    commit_value = shift_value;
                                else if (ENABLE_MOV && operation == MOVE_TO_A)
                                    commit_value = b;
                                else if (ENABLE_MOV && operation == MOVE_TO_B)
                                    commit_value = a;
                                if (take_branch)
                                    commit_next_pc = extension;
                                if (commit_halt)
                                    next_state = HALTED;
                                else
                                    next_state = FETCH_HEADER;
                            end
                        end
                    endcase
                end
                REQUEST_DATA: if (accepted) next_state = WAIT_DATA;
                WAIT_DATA: if (cpu_response) begin
                    exception = resp_error;
                    exception_address = data_address;
                    if (resp_error == 0) begin
                        if (is_return && target_error != 0) begin
                            exception = target_error;
                            exception_address = resp_data;
                        end else begin
                            commit = 1'b1;
                            commit_a = operation == LDA && !is_return;
                            commit_memory = operation == STA;
                            commit_sp = ENABLE_STACK && stack_transfer;
                            commit_value = resp_data;
                            if (is_call || is_return)
                                commit_next_pc = target_address;
                            next_state = FETCH_HEADER;
                        end
                    end
                end
                HALTED, FAULTED: ;
                default: next_state = FAULTED;
            endcase
            if (exception != 0 || stack_exception != 0)
                next_state = FAULTED;
        end
    end

    always_ff @(posedge clk) begin
        if (reset) begin
            state <= IDLE;
            operation <= INVALID;
            pending <= 1'b0;
            owner_program <= 1'b0;
            pc <= '0;
            instruction_pc <= '0;
            header <= '0;
            extension <= '0;
            has_extension <= 1'b0;
            indirect <= 1'b0;
            stack_transfer <= 1'b0;
            subroutine <= 1'b0;
            sp <= ENABLE_STACK ? STACK_TOP : 16'd0;
            take_branch <= 1'b0;
            alu_op <= '0;
            retire_valid <= 1'b0;
            retire_pc <= '0;
            retire_header <= '0;
            retire_has_extension <= 1'b0;
            retire_extension <= '0;
            retire_next_pc <= '0;
            retire_a_we <= 1'b0;
            retire_b_we <= 1'b0;
            retire_flags_we <= 1'b0;
            retire_memory_we <= 1'b0;
            retire_value <= '0;
            retire_memory_address <= '0;
            retire_memory_data <= '0;
            retire_z <= 1'b0;
            retire_c <= 1'b0;
            retire_sp_we <= 1'b0;
            retire_sp <= '0;
            retire_halt <= 1'b0;
            fault_valid <= 1'b0;
            fault_cause <= '0;
            stack_fault <= '0;
            fault_pc <= '0;
            fault_address <= '0;
        end else begin
            state <= next_state;
            if (accepted) begin
                pending <= 1'b1;
                owner_program <= !running;
                if (state == FETCH_HEADER)
                    instruction_pc <= pc;
            end else if (responded) begin
                pending <= 1'b0;
            end

            if (cpu_response && resp_error == 0) begin
                if (state == WAIT_HEADER) begin
                    header <= resp_data;
                    pc <= pc + 16'd2;
                end else if (state == WAIT_EXTENSION) begin
                    extension <= resp_data;
                    pc <= pc + 16'd2;
                end
            end
            if (state == DECODE) begin
                operation <= decoded_op;
                alu_op <= decoded_alu;
                has_extension <= decoded_extension;
                indirect <= decoded_indirect;
                stack_transfer <= decoded_stack;
                subroutine <= decoded_subroutine;
                take_branch <= decoded_op == JMP || (decoded_op == JZ && z) || (decoded_op == JNZ && !z);
            end

            retire_valid <= commit;
            retire_sp_we <= commit_sp;
            if (commit_sp) begin
                sp <= next_sp;
                retire_sp <= next_sp;
            end
            if (commit) begin
                pc <= commit_next_pc;
                retire_pc <= instruction_pc;
                retire_header <= header;
                retire_has_extension <= has_extension;
                retire_extension <= extension;
                retire_next_pc <= commit_next_pc;
                retire_a_we <= commit_a;
                retire_b_we <= commit_b;
                retire_flags_we <= commit_flags;
                retire_memory_we <= commit_memory;
                retire_value <= commit_value;
                retire_memory_address <= data_address;
                retire_memory_data <= store_value;
                retire_z <= flag_z_in;
                retire_c <= flag_c_in;
                retire_halt <= commit_halt;
            end

            fault_valid <= exception != 0 || stack_exception != 0;
            if (exception != 0 || stack_exception != 0) begin
                fault_cause <= exception;
                stack_fault <= stack_exception;
                fault_pc <= instruction_pc;
                fault_address <= exception_address;
            end
        end
    end
endmodule
