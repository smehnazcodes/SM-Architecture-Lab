`timescale 1ns/1ps

module sm_primitives_tb #(
    parameter integer WIDTH = 8
);
    localparam logic [WIDTH-1:0] HIGH_BIT = WIDTH'(1) << (WIDTH - 1);
    localparam integer EXHAUSTIVE_LIMIT = WIDTH == 4 ? 16 : 256;

    logic clk = 0;
    logic reset, load;
    logic [WIDTH-1:0] a, b;
    logic [2:0] op;
    wire [WIDTH-1:0] mux_result, stored, sum, arithmetic_result, alu_result;
    wire adder_carry, arithmetic_carry, zero, alu_carry;
    int seed = 37849;
    int checked = 0;

    always #5 clk = ~clk;

    sm_mux #(.WIDTH(WIDTH)) mux (.d0(a), .d1(b), .select(op[0]), .y(mux_result));
    sm_register #(.WIDTH(WIDTH)) storage (
        .clk(clk), .reset(reset), .load(load), .data_in(a), .data_out(stored)
    );
    sm_ripple_adder #(.WIDTH(WIDTH)) adder (
        .a(a), .b(b), .carry_in(op[0]), .sum(sum), .carry_out(adder_carry)
    );
    sm_add_sub #(.WIDTH(WIDTH)) arithmetic (
        .a(a), .b(b), .subtract(op[0]), .result(arithmetic_result), .carry_out(arithmetic_carry)
    );
    sm_alu #(.WIDTH(WIDTH)) alu (.a(a), .b(b), .op(op), .result(alu_result), .zero(zero), .carry(alu_carry));

    task automatic check(input logic [WIDTH-1:0] left, right, input logic [2:0] operation);
        logic [WIDTH:0] expected_sum;
        logic [WIDTH-1:0] expected_arithmetic, expected_alu;
        logic expected_arithmetic_carry, expected_alu_carry;

        a = left;
        b = right;
        op = operation;
        expected_sum = {1'b0, left} + {1'b0, right};
        if (operation[0]) begin
            expected_arithmetic = left - right;
            expected_arithmetic_carry = left >= right;
            expected_sum = expected_sum + 1'b1;
        end else begin
            {expected_arithmetic_carry, expected_arithmetic} = expected_sum;
        end

        expected_alu_carry = 1'b0;
        case (operation)
            3'd0, 3'd1: {expected_alu_carry, expected_alu} = {expected_arithmetic_carry, expected_arithmetic};
            3'd2: expected_alu = left & right;
            3'd3: expected_alu = left | right;
            3'd4: expected_alu = left ^ right;
            default: expected_alu = '0;
        endcase
        #1;
        if (mux_result !== (operation[0] ? right : left) ||
            {adder_carry, sum} !== expected_sum ||
            {arithmetic_carry, arithmetic_result} !== {expected_arithmetic_carry, expected_arithmetic} ||
            {alu_carry, alu_result, zero} !== {expected_alu_carry, expected_alu, (expected_alu == '0)})
            $fatal(1, "WIDTH=%0d a=%h b=%h op=%b mux=%h sum=%b:%h arithmetic=%b:%h alu=%b:%h z=%b",
                   WIDTH, left, right, operation, mux_result, adder_carry, sum,
                   arithmetic_carry, arithmetic_result, alu_carry, alu_result, zero);
        checked++;
    endtask

    task automatic check_register(
        input logic do_reset, do_load,
        input logic [WIDTH-1:0] value, before_edge, after_edge
    );
        @(negedge clk);
        reset = do_reset;
        load = do_load;
        a = value;
        #1;
        if (stored !== before_edge)
            $fatal(1, "WIDTH=%0d register changed before the rising edge: %h", WIDTH, stored);
        @(posedge clk);
        #1;
        if (stored !== after_edge)
            $fatal(1, "WIDTH=%0d register expected %h, got %h", WIDTH, after_edge, stored);
    endtask

    initial begin
        reset = 1;
        load = 0;
        a = '0;
        b = '0;
        op = '0;
        seed = $urandom(seed);
        @(posedge clk);
        #1;
        if (stored !== '0) $fatal(1, "Initial synchronous reset failed");
        check_register(0, 1, HIGH_BIT, '0, HIGH_BIT);
        check_register(0, 0, '1, HIGH_BIT, HIGH_BIT);
        check_register(1, 1, '1, HIGH_BIT, '0);
        check_register(0, 1, '1, '0, '1);
        check_register(0, 0, '0, '1, '1);

        check('1, WIDTH'(1), 3'd0);              // Full-width carry and wrapped zero.
        check(HIGH_BIT - WIDTH'(1), WIDTH'(1), 3'd0); // Carry into the sign bit.
        check('0, WIDTH'(1), 3'd1);              // Borrow.
        check(HIGH_BIT, HIGH_BIT, 3'd1);          // No borrow and zero.
        check(HIGH_BIT, '0, 3'd4);               // Only the highest bit is set.
        if (WIDTH >= 16)
            check(WIDTH'('hFF), WIDTH'(1), 3'd0); // Carry across the original byte boundary.

        if (WIDTH == 4 || WIDTH == 8) begin
            for (int left = 0; left < EXHAUSTIVE_LIMIT; left++)
                for (int right = 0; right < EXHAUSTIVE_LIMIT; right++)
                    for (int operation = 0; operation < 8; operation++)
                        check(WIDTH'(left), WIDTH'(right), 3'(operation));
        end else begin
            repeat (2048)
                check(WIDTH'({$urandom, $urandom}), WIDTH'({$urandom, $urandom}), 3'($urandom));
        end
        $display("PASS: WIDTH=%0d, %0d combinational vectors plus register reset/load/hold", WIDTH, checked);
        $finish;
    end
endmodule
