// Combinational RV32I decode/execute. A trap suppresses all architectural writes.
module rv_integer_execute #(parameter integer XLEN = 32) (
    input  logic [31:0] instruction,
    input  logic [XLEN-1:0] pc, lhs, rhs,
    output logic [XLEN-1:0] next_pc, result, address, store_data, bad_address,
    output logic        rd_write, data_access, data_write, trap,
    output logic [XLEN/8-1:0] store_mask,
    output logic [3:0] cause
);
    localparam integer LANES = XLEN / 8;
    localparam integer LANE_BITS = $clog2(LANES);
    localparam integer SHIFT_BITS = $clog2(XLEN);
    logic [6:0] opcode, funct7;
    logic [2:0] funct3;
    logic [XLEN-1:0] immediate_i, immediate_s, immediate_b, immediate_j, immediate_u;
    logic [31:0] word_result;
    logic [LANE_BITS-1:0] lane;
    logic wide_access;
    logic branch_taken, control_transfer, legal, halfword, word_access;

    assign opcode = instruction[6:0];
    assign funct3 = instruction[14:12];
    assign funct7 = instruction[31:25];
    assign immediate_i = {{(XLEN-12){instruction[31]}}, instruction[31:20]};
    assign immediate_s = {{(XLEN-12){instruction[31]}}, instruction[31:25], instruction[11:7]};
    assign immediate_b = {{(XLEN-13){instruction[31]}}, instruction[31], instruction[7],
                          instruction[30:25], instruction[11:8], 1'b0};
    assign immediate_j = {{(XLEN-21){instruction[31]}}, instruction[31], instruction[19:12],
                          instruction[20], instruction[30:21], 1'b0};

    assign immediate_u = {{(XLEN-32){instruction[31]}}, instruction[31:12], 12'b0};
    assign lane = address[LANE_BITS-1:0];

    always @* begin
        next_pc = pc + XLEN'(4);
        result = '0;
        address = '0;
        store_data = '0;
        store_mask = '0;
        bad_address = '0;
        rd_write = 1'b0;
        data_access = 1'b0;
        data_write = 1'b0;
        trap = 1'b0;
        cause = '0;
        branch_taken = 1'b0;
        control_transfer = 1'b0;
        legal = 1'b1;
        halfword = 1'b0;
        word_access = 1'b0;
        wide_access = 1'b0;
        word_result = '0;

        case (opcode)
            7'h37: begin // LUI
                rd_write = 1'b1;
                result = immediate_u;
            end
            7'h17: begin // AUIPC
                rd_write = 1'b1;
                result = pc + immediate_u;
            end
            7'h6f: begin // JAL
                control_transfer = 1'b1;
                rd_write = 1'b1;
                result = next_pc;
                next_pc = pc + immediate_j;
            end
            7'h67: begin // JALR
                legal = funct3 == 0;
                control_transfer = 1'b1;
                rd_write = 1'b1;
                result = next_pc;
                next_pc = (lhs + immediate_i) & ~XLEN'(1);
            end
            7'h63: begin
                case (funct3)
                    3'h0: branch_taken = lhs == rhs;
                    3'h1: branch_taken = lhs != rhs;
                    3'h4: branch_taken = $signed(lhs) < $signed(rhs);
                    3'h5: branch_taken = $signed(lhs) >= $signed(rhs);
                    3'h6: branch_taken = lhs < rhs;
                    3'h7: branch_taken = lhs >= rhs;
                    default: legal = 1'b0;
                endcase
                if (branch_taken) begin
                    control_transfer = 1'b1;
                    next_pc = pc + immediate_b;
                end
            end
            7'h03: begin
                data_access = 1'b1;
                rd_write = 1'b1;
                address = lhs + immediate_i;
                case (funct3)
                    3'h0, 3'h4: ;
                    3'h1, 3'h5: halfword = 1'b1;
                    3'h2: word_access = 1'b1;
                    3'h3: begin legal = XLEN == 64; wide_access = 1'b1; end
                    3'h6: begin legal = XLEN == 64; word_access = 1'b1; end
                    default: legal = 1'b0;
                endcase
            end
            7'h23: begin
                data_access = 1'b1;
                data_write = 1'b1;
                address = lhs + immediate_s;
                case (funct3)
                    3'h0: store_mask = LANES'(1) << lane;
                    3'h1: begin
                        halfword = 1'b1;
                        store_mask = LANES'(3) << lane;
                    end
                    3'h2: begin
                        word_access = 1'b1;
                        store_mask = LANES'(15) << lane;
                    end
                    3'h3: begin
                        legal = XLEN == 64;
                        wide_access = 1'b1;
                        store_mask = '1;
                    end
                    default: legal = 1'b0;
                endcase
                store_data = rhs << {lane, 3'b0};
            end
            7'h13: begin
                rd_write = 1'b1;
                case (funct3)
                    3'h0: result = lhs + immediate_i;
                    3'h1: begin
                        legal = XLEN == 64 ? instruction[31:26] == 0 : funct7 == 0;
                        result = lhs << instruction[20 +: SHIFT_BITS];
                    end
                    3'h2: result = {{(XLEN-1){1'b0}}, $signed(lhs) < $signed(immediate_i)};
                    3'h3: result = {{(XLEN-1){1'b0}}, lhs < immediate_i};
                    3'h4: result = lhs ^ immediate_i;
                    3'h5: begin
                        legal = XLEN == 64 ? (instruction[31:26] == 0 || instruction[31:26] == 6'h10)
                                           : (funct7 == 0 || funct7 == 7'h20);
                        if (instruction[30])
                            result = $signed(lhs) >>> instruction[20 +: SHIFT_BITS];
                        else
                            result = lhs >> instruction[20 +: SHIFT_BITS];
                    end
                    3'h6: result = lhs | immediate_i;
                    3'h7: result = lhs & immediate_i;
                endcase
            end
            7'h33: begin
                rd_write = 1'b1;
                legal = funct7 == 0 || (funct7 == 7'h20 && (funct3 == 0 || funct3 == 5));
                case (funct3)
                    3'h0: result = funct7 == 7'h20 ? lhs - rhs : lhs + rhs;
                    3'h1: result = lhs << rhs[SHIFT_BITS-1:0];
                    3'h2: result = {{(XLEN-1){1'b0}}, $signed(lhs) < $signed(rhs)};
                    3'h3: result = {{(XLEN-1){1'b0}}, lhs < rhs};
                    3'h4: result = lhs ^ rhs;
                    3'h5: begin
                        if (funct7 == 7'h20)
                            result = $signed(lhs) >>> rhs[SHIFT_BITS-1:0];
                        else
                            result = lhs >> rhs[SHIFT_BITS-1:0];
                    end
                    3'h6: result = lhs | rhs;
                    3'h7: result = lhs & rhs;
                endcase
            end
            7'h1b: begin // RV64I OP-IMM-32. The word is always sign-extended.
                rd_write = 1'b1;
                legal = XLEN == 64;
                case (funct3)
                    3'h0: word_result = lhs[31:0] + immediate_i[31:0];
                    3'h1: begin
                        legal = legal && funct7 == 0;
                        word_result = lhs[31:0] << instruction[24:20];
                    end
                    3'h5: begin
                        legal = legal && (funct7 == 0 || funct7 == 7'h20);
                        if (funct7 == 7'h20)
                            word_result = $signed(lhs[31:0]) >>> instruction[24:20];
                        else
                            word_result = lhs[31:0] >> instruction[24:20];
                    end
                    default: legal = 1'b0;
                endcase
                result = {{(XLEN-32){word_result[31]}}, word_result};
            end
            7'h3b: begin // RV64I OP-32. Register shift counts use five bits.
                rd_write = 1'b1;
                legal = XLEN == 64 && (funct7 == 0 || (funct7 == 7'h20 && (funct3 == 0 || funct3 == 5)));
                case (funct3)
                    3'h0: word_result = funct7 == 7'h20 ? lhs[31:0] - rhs[31:0] : lhs[31:0] + rhs[31:0];
                    3'h1: word_result = lhs[31:0] << rhs[4:0];
                    3'h5: begin
                        if (funct7 == 7'h20)
                            word_result = $signed(lhs[31:0]) >>> rhs[4:0];
                        else
                            word_result = lhs[31:0] >> rhs[4:0];
                    end
                    default: legal = 1'b0;
                endcase
                result = {{(XLEN-32){word_result[31]}}, word_result};
            end
            7'h0f: legal = funct3 == 0; // FENCE: only ordered RAM, no outstanding work.
            7'h73: begin
                case (instruction)
                    32'h0000_0073: begin trap = 1'b1; cause = 4'd8; end // ECALL, lab EEI
                    32'h0010_0073: begin trap = 1'b1; cause = 4'd3; end // EBREAK
                    default: legal = 1'b0;
                endcase
            end
            default: legal = 1'b0;
        endcase

        if (!legal) begin
            trap = 1'b1;
            cause = 4'd2;
            bad_address = XLEN'(instruction);
        end else if (control_transfer && next_pc[1:0] != 0) begin
            trap = 1'b1;
            cause = 4'd0;
            bad_address = next_pc;
        end else if ((word_access && address[1:0] != 0) || (halfword && address[0]) ||
                     (wide_access && lane != 0)) begin
            trap = 1'b1;
            cause = data_write ? 4'd6 : 4'd4;
            bad_address = address;
        end
    end
endmodule
