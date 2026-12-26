`timescale 1ns/1ps
module rv_register_file_tb #(
    parameter integer XLEN = 32,
    parameter bit REGISTERED_READ = 1'b0
);
    logic clk = 0, write_enable = 0;
    logic [4:0] write_address = 0, read_address_a = 0, read_address_b = 0;
    logic [XLEN-1:0] write_data = 0;
    wire [XLEN-1:0] read_data_a, read_data_b;
    logic [XLEN-1:0] previous_a = 0, previous_b = 0;

    always #5 clk = ~clk;
    rv_register_file #(.XLEN(XLEN), .REGISTERED_READ(REGISTERED_READ)) dut (.*);

    function automatic logic [XLEN-1:0] pattern(input int index);
        return XLEN'(64'h8001_0002_8000_0000 | (64'(index) << 40) | 64'(index * 359));
    endfunction

    task automatic write_register(input int index, input logic [XLEN-1:0] value);
        @(negedge clk);
        read_address_a = 0;
        read_address_b = 0;
        write_enable = 1;
        write_address = 5'(index);
        write_data = value;
        @(posedge clk);
        #1;
        write_enable = 0;
        previous_a = 0;
        previous_b = 0;
    endtask

    task automatic read_pair(
        input int first, second,
        input logic [XLEN-1:0] expected_a, expected_b
    );
        @(negedge clk);
        read_address_a = 5'(first);
        read_address_b = 5'(second);
        #1;
        if (REGISTERED_READ) begin
            if (read_data_a !== previous_a || read_data_b !== previous_b)
                $fatal(1, "registered read changed before its edge");
        end else if (read_data_a !== expected_a || read_data_b !== expected_b)
            $fatal(1, "asynchronous read mismatch before edge for %0d and %0d", first, second);
        @(posedge clk);
        #1;
        if (read_data_a !== expected_a || read_data_b !== expected_b)
            $fatal(1, "read mismatch for %0d and %0d", first, second);
        previous_a = expected_a;
        previous_b = expected_b;
    endtask

    initial begin
        write_register(0, '1);
        read_pair(0, 0, '0, '0);
        for (int index = 1; index <= 31; index++)
            write_register(index, pattern(index));
        for (int index = 1; index <= 31; index++)
            read_pair(index, 32 - index, pattern(index), pattern(32 - index));
        read_pair(0, 31, '0, pattern(31));
        read_pair(31, 0, pattern(31), '0);
        write_register(31, '0);
        read_pair(31, 15, '0, pattern(15));
        $display("PASS: XLEN=%0d REGISTERED_READ=%0d", XLEN, REGISTERED_READ);
        $finish;
    end
endmodule
