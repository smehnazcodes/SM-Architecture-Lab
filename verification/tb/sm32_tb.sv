`timescale 1ns/1ps
module sm32_tb #(parameter bit STALLS = 0, parameter integer XLEN = 32);
    logic clk = 0, reset = 1, start = 0;
    wire running, trapped, retire_valid;
    wire [XLEN-1:0] retire_pc, retire_next_pc;
    wire [31:0] retire_instruction;
    wire [4:0] retire_rd;
    wire [XLEN-1:0] retire_rd_data;
    wire retire_mem_valid;
    wire [XLEN-1:0] retire_mem_address, retire_store_data;
    wire [XLEN/8-1:0] retire_store_mask;
    wire trap_valid;
    wire [3:0] trap_cause;
    wire [XLEN-1:0] trap_pc, trap_value;
    wire req_valid, req_ready, resp_valid;
    wire [XLEN-1:0] req_address, req_store_data;
    wire [XLEN/8-1:0] req_store_mask;
    int cycle = 0;
    logic outstanding = 0, was_stalled = 0;
    logic [2*XLEN+XLEN/8-1:0] held_request;
    string image_path;
    int last_word;
    wire [XLEN-1:0] word_zero;
    logic [XLEN-1:0] expected_word_zero;

    always #5 clk = ~clk;
    if (STALLS) begin : delayed
        wire ram_ready, ram_valid, ram_error;
        wire [XLEN-1:0] ram_data;
        wire allow_request = cycle % 3 == 0;
        logic resp_error;
        logic [XLEN-1:0] resp_data;
        int delay_count;

        assign req_ready = allow_request && ram_ready;
        assign resp_valid = !reset && delay_count == 1;
        rv_integer_core #(.XLEN(XLEN)) core (.*);
        assign word_zero = memory.words[0];
        rv_integer_ram #(.XLEN(XLEN)) memory (
            .clk(clk), .reset(reset), .req_valid(req_valid && allow_request), .req_ready(ram_ready),
            .req_address(req_address), .req_store_data(req_store_data), .req_store_mask(req_store_mask),
            .resp_valid(ram_valid), .resp_error(ram_error), .resp_data(ram_data)
        );
        initial begin
            wait (image_path != "");
            $readmemh(image_path, memory.words, 0, last_word);
        end
        always @(posedge clk) begin
            if (reset)
                delay_count <= 0;
            else if (ram_valid) begin
                delay_count <= 3;
                resp_error <= ram_error;
                resp_data <= ram_data;
            end else if (delay_count > 0)
                delay_count <= delay_count - 1;
        end
    end else if (XLEN == 32) begin : direct
        sm32_system system (.*);
        assign word_zero = system.memory.words[0];
        assign req_valid = system.req_valid;
        assign req_ready = system.req_ready;
        assign req_address = system.req_address;
        assign req_store_data = system.req_store_data;
        assign req_store_mask = system.req_store_mask;
        assign resp_valid = system.resp_valid;
        initial begin
            wait (image_path != "");
            $readmemh(image_path, system.memory.words, 0, last_word);
        end
    end

    else begin : direct64
        sm64_system system (.*);
        assign word_zero = system.memory.words[0];
        assign req_valid = system.req_valid;
        assign req_ready = system.req_ready;
        assign req_address = system.req_address;
        assign req_store_data = system.req_store_data;
        assign req_store_mask = system.req_store_mask;
        assign resp_valid = system.resp_valid;
        initial begin
            wait (image_path != "");
            $readmemh(image_path, system.memory.words, 0, last_word);
        end
    end

    always @(posedge clk) begin
        if (reset) begin
            outstanding <= 0;
            was_stalled <= 0;
        end else begin
            cycle <= cycle + 1;
            if (was_stalled && (!req_valid || held_request !== {req_address, req_store_data, req_store_mask}))
                $fatal(1, "request changed while stalled");
            was_stalled <= req_valid && !req_ready;
            held_request <= {req_address, req_store_data, req_store_mask};
            if (req_valid && req_ready) begin
                if (outstanding)
                    $fatal(1, "second outstanding request");
                outstanding <= 1;
                if (req_address == 0)
                    for (integer lane = 0; lane < XLEN/8; lane = lane + 1)
                        if (req_store_mask[lane])
                            expected_word_zero[8*lane +: 8] <= req_store_data[8*lane +: 8];
                if (req_store_mask != 0 && req_address < 16384)
                    $display("W %08h %01h %08h", req_address, req_store_mask, req_store_data);
            end
            if (resp_valid) begin
                if (!outstanding)
                    $fatal(1, "response without an outstanding request");
                outstanding <= 0;
            end
        end
    end

    always @(negedge clk) begin
        if (retire_valid && trap_valid)
            $fatal(1, "instruction retired and trapped simultaneously");
        if (retire_valid)
            $display("R %08h %08h %08h %02h %08h %01h %08h %01h %08h",
                     retire_pc, retire_instruction, retire_next_pc, retire_rd, retire_rd_data,
                     retire_mem_valid, retire_mem_address, retire_store_mask, retire_store_data);
        if (trap_valid)
            $display("T %01h %08h %08h", trap_cause, trap_pc, trap_value);
    end

    initial begin
        if (!$value$plusargs("last_word=%d", last_word) || !$value$plusargs("image=%s", image_path))
            $fatal(1, "expected image and last_word");
        repeat (2) @(negedge clk);
        expected_word_zero = word_zero;
        reset = 0;
        start = 1;
        @(negedge clk);
        start = 0;
        wait (trapped);
        repeat (3) begin
            @(posedge clk);
            #1;
            if (retire_valid || trap_valid || req_valid || running)
                $fatal(1, "activity after trap");
        end
        if (word_zero !== expected_word_zero)
            $fatal(1, "store to an unmapped or misaligned address aliased RAM word zero");
        $finish;
    end

    initial begin
        repeat (2000) @(posedge clk);
        $fatal(1, "execution did not trap within cycle limit");
    end
endmodule
