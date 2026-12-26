`timescale 1ns/1ps
module sm16_cpu_tb #(
    parameter bit STALL_MODE = 1'b0,
    parameter bit ENABLE_SHL = 1'b0,
    parameter bit ENABLE_CMP = 1'b0,
    parameter bit ENABLE_MOV = 1'b0,
    parameter bit ENABLE_INDIRECT = 1'b0,
    parameter bit ENABLE_STACK = 1'b0,
    parameter bit ENABLE_CALL_RET = 1'b0
);
    logic clk = 0;
    logic reset = 1, start = 0, program_valid = 0;
    logic [15:0] program_address = 0, program_data = 0;
    wire start_ready, running, halted, faulted, program_ready, program_done;
    wire [1:0] program_error;
    wire req_valid, req_write, req_ready, resp_valid;
    wire [15:0] req_address, req_data;
    wire [15:0] pc, a, b, retire_pc, retire_header, retire_extension, retire_next_pc;
    wire [15:0] retire_value, retire_memory_address, retire_memory_data, fault_pc, fault_address;
    wire z, c, retire_valid, retire_has_extension, retire_halt;
    wire retire_a_we, retire_b_we, retire_flags_we, retire_memory_we, retire_z, retire_c, fault_valid;
    wire [1:0] fault_cause, stack_fault;
    wire [15:0] sp, retire_sp;
    wire retire_sp_we;

    wire ram_ready, ram_valid;
    wire [1:0] ram_error;
    wire [15:0] ram_data;
    logic [1:0] resp_error;
    logic [15:0] resp_data;
    logic reset_probe, probe_phase = 0;
    int cycle, response_delay, start_cycle, reads, writes;
    logic channel_busy, held_request;
    logic [32:0] held_payload;
    wire allow_request = !STALL_MODE || cycle % 3 == 0;

    always #5 clk = ~clk;
    wire [15:0] last_ram_word;
    if (STALL_MODE) begin : delayed_bus
        wire [1:0] bus_error = resp_error;
        wire [15:0] bus_data = resp_data;
        assign req_ready = allow_request && ram_ready;
        assign resp_valid = !reset && response_delay == 1;
        assign last_ram_word = ram.words[8191];

        sm16_cpu #(.ENABLE_SHL(ENABLE_SHL), .ENABLE_CMP(ENABLE_CMP), .ENABLE_MOV(ENABLE_MOV),
                   .ENABLE_INDIRECT(ENABLE_INDIRECT), .ENABLE_STACK(ENABLE_STACK), .ENABLE_CALL_RET(ENABLE_CALL_RET)) dut (.resp_error(bus_error), .resp_data(bus_data), .*);
        sm16_ram ram (
            .clk(clk), .reset(reset), .req_valid(req_valid && allow_request), .req_ready(ram_ready),
            .req_write(req_write), .req_address(req_address), .req_data(req_data),
            .resp_valid(ram_valid), .resp_error(ram_error), .resp_data(ram_data)
        );
    end else begin : direct_bus
        sm16_system #(.ENABLE_SHL(ENABLE_SHL), .ENABLE_CMP(ENABLE_CMP), .ENABLE_MOV(ENABLE_MOV),
                   .ENABLE_INDIRECT(ENABLE_INDIRECT), .ENABLE_STACK(ENABLE_STACK), .ENABLE_CALL_RET(ENABLE_CALL_RET)) dut (.*);
        assign req_valid = dut.req_valid;
        assign req_ready = dut.req_ready;
        assign req_write = dut.req_write;
        assign req_address = dut.req_address;
        assign req_data = dut.req_data;
        assign resp_valid = dut.resp_valid;
        assign last_ram_word = dut.memory.words[8191];
        assign ram_valid = 1'b0;
        assign ram_ready = 1'b0;
        assign ram_error = '0;
        assign ram_data = '0;
    end

    always @(posedge clk) begin
        if (reset) begin
            cycle <= 0;
            start_cycle <= 0;
            reads <= 0;
            writes <= 0;
            response_delay <= 0;
            channel_busy <= 0;
            held_request <= 0;
            if (req_valid || start_ready || program_ready || program_done)
                $fatal(1, "reset must block handshakes");
        end else begin
            cycle <= cycle + 1;
            if (start && start_ready)
                start_cycle <= cycle + 1;
            if (running && req_valid && req_ready) begin
                if (req_write)
                    writes <= writes + 1;
                else
                    reads <= reads + 1;
            end
            if (ram_valid && STALL_MODE) begin
                response_delay <= 3;
                resp_data <= ram_data;
                resp_error <= ram_error;
            end else if (response_delay > 0) begin
                response_delay <= response_delay - 1;
            end

            if (held_request && (!req_valid || {req_write, req_address, req_data} !== held_payload))
                $fatal(1, "request changed while stalled");
            held_request <= req_valid && !req_ready;
            held_payload <= {req_write, req_address, req_data};

            if (req_valid && req_ready) begin
                if (channel_busy)
                    $fatal(1, "more than one outstanding transaction");
                channel_busy <= 1;
                if (running && req_write && req_address[15:14] == 0 && !req_address[0] && !probe_phase)
                    $display("W %h %h", req_address, req_data);
            end
            if (resp_valid) begin
                if (!channel_busy)
                    $fatal(1, "response without an outstanding transaction");
                channel_busy <= 0;
            end
            if (running && (program_ready || program_done))
                $fatal(1, "programming port exposed during execution");
        end
    end

    always @(negedge clk) begin
        if (!reset && !probe_phase) begin
            if (retire_valid && fault_valid)
                $fatal(1, "instruction both retired and faulted");
            if (retire_valid)
                $display("R %h %h %b %h %h %b %b %h %b %b %b %b %h %h %b",
                         retire_pc, retire_header, retire_has_extension, retire_extension, retire_next_pc,
                         retire_a_we, retire_b_we, retire_value, retire_flags_we, retire_z, retire_c,
                         retire_memory_we, retire_memory_address, retire_memory_data, retire_halt);
            if (retire_valid && retire_sp_we)
                $display("P %h", retire_sp);
            if (fault_valid)
                $display("F %h %d %h", fault_pc,
                         stack_fault != 0 ? (3'd3 + {1'b0, stack_fault}) : {1'b0, fault_cause}, fault_address);
        end
    end

    // Drive one loader transaction and keep its payload stable until acceptance.
    task automatic program_word(
        input logic [15:0] address, value,
        input logic [1:0] expected_error,
        input logic simultaneous_start
    );
        @(negedge clk);
        program_address = address;
        program_data = value;
        program_valid = 1;
        start = simultaneous_start;
        do @(posedge clk); while (!program_ready);
        if (start_ready || running)
            $fatal(1, "loader must take precedence over start");
        @(negedge clk);
        program_valid = 0;
        start = 0;
        do @(posedge clk); while (!program_done);
        if (program_error !== expected_error || running)
            $fatal(1, "wrong programming response at %h", address);
    endtask

    task automatic start_run;
        @(negedge clk);
        start = 1;
        do @(posedge clk); while (!start_ready);
        @(negedge clk);
        start = 0;
    endtask

    task automatic do_reset;
        @(negedge clk);
        reset = 1;
        @(posedge clk);
        #1;
        if (sp !== (ENABLE_STACK ? 16'h4000 : 16'h0000) ||
            {a, b, z, c, pc, retire_valid, retire_sp_we, fault_valid, halted, faulted, stack_fault} !== '0)
            $fatal(1, "reset did not clear architectural/control state");
        @(negedge clk);
        reset = 0;
    endtask

    string image_path;
    integer image_file, scan, word_count;
    logic [15:0] image_word;
    logic [15:0] probe_data = 16'hbeef;
    initial begin
        reset_probe = $test$plusargs("reset_probe");
        if ($value$plusargs("probe_data=%h", probe_data) && !reset_probe)
            $fatal(1, "probe_data requires reset_probe");
        if (!$value$plusargs("words=%s", image_path))
            $fatal(1, "expected +words=<loader word image>");
        repeat (2) @(negedge clk);
        reset = 0;
        program_word(16'h0001, 16'h00ff, 2'd1, 1'b1);
        program_word(16'h4000, 16'h00ff, 2'd2, 1'b0);

        image_file = $fopen(image_path, "r");
        if (image_file == 0)
            $fatal(1, "cannot open loader image");
        word_count = 0;
        scan = $fscanf(image_file, "%h", image_word);
        while (scan == 1) begin
            if (word_count == 8192)
                $fatal(1, "oversized loader image");
            program_word(16'(2 * word_count), image_word, 2'd0, 1'b0);
            word_count++;
            scan = $fscanf(image_file, "%h", image_word);
        end
        $fclose(image_file);
        if (word_count == 0)
            $fatal(1, "empty loader image");

        if (reset_probe) begin
            if (!STALL_MODE)
                $fatal(1, "reset probe requires a delayed response");
            probe_phase = 1;
            start_run();
            do @(posedge clk); while (!(req_valid && req_ready && !req_write));
            do_reset(); // Cancel an accepted fetch before the delayed response.
            start_run();
            do @(posedge clk); while (!(req_valid && req_ready && req_write));
            if (req_address !== 16'h3ffe || req_data !== probe_data)
                $fatal(1, "unexpected store for reset probe");
            do_reset(); // The RAM commit survives even though the store did not retire.
            if (last_ram_word !== probe_data)
                $fatal(1, "reset rolled back an accepted store");
            if (ENABLE_STACK) begin
                start_run();
                do @(posedge clk); while (!(req_valid && req_ready && !req_write && req_address == 16'h3ffe));
                if (sp !== 16'h3ffe)
                    $fatal(1, "POP must not advance SP when its read is only accepted");
                do_reset(); // Cancel a POP after its read was accepted but before its response.
                if (last_ram_word !== probe_data)
                    $fatal(1, "reset during POP changed the stacked word");
            end
            probe_phase = 0;
            $display("RESET_OK");
        end

        start_run();
        // Attempt to overwrite the first word once execution owns the RAM.
        program_address = 16'h0000;
        program_data = 16'h00ff;
        program_valid = 1;
        @(posedge clk);
        if (!running || program_ready)
            $fatal(1, "running CPU must reject loader writes");
        @(negedge clk);
        program_valid = 0;

        wait (halted || faulted);
        @(negedge clk);
        #1;
        $display("S %h %h %b %b %h %b %b", a, b, z, c, pc, halted, faulted);
        if (ENABLE_STACK)
            $display("T %h", sp);
        $display("M %0d %0d %0d", cycle - start_cycle, reads, writes);
        repeat (3) begin
            @(posedge clk);
            #1;
            if (req_valid || running || retire_valid || fault_valid)
                $fatal(1, "activity after terminal state");
        end
        $finish;
    end

    initial begin
        repeat (200000) @(posedge clk);
        $fatal(1, "simulation timed out");
    end
endmodule
