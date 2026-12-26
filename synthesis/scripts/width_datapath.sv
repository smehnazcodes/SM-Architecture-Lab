// Width-only experiment: identical launch/capture boundaries at every WIDTH.
module width_datapath #(parameter integer WIDTH = 8) (
    input wire clk,
    input wire [WIDTH-1:0] a, b,
    input wire [2:0] op,
    output logic [WIDTH-1:0] result,
    output logic zero, carry
);
    logic [WIDTH-1:0] a_q, b_q;
    logic [2:0] op_q;
    wire [WIDTH-1:0] result_d;
    wire zero_d, carry_d;

    sm_alu #(.WIDTH(WIDTH)) dut (
        .a(a_q), .b(b_q), .op(op_q), .result(result_d), .zero(zero_d), .carry(carry_d)
    );

    always_ff @(posedge clk) begin
        a_q <= a;
        b_q <= b;
        op_q <= op;
        result <= result_d;
        zero <= zero_d;
        carry <= carry_d;
    end
endmodule
