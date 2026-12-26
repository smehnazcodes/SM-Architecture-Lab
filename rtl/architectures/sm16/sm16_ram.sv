module sm16_ram (
    input  logic        clk, reset,
    input  logic        req_valid, req_write,
    input  logic [15:0] req_address, req_data,
    output logic        req_ready,
    output logic        resp_valid,
    output logic [1:0]  resp_error,
    output logic [15:0] resp_data
);
    logic [15:0] words [0:8191];
    logic [1:0] address_error;
    sm16_address_check check_address (.address(req_address), .error(address_error));

    assign req_ready = !reset && !resp_valid;

    // The response is delivered on the cycle following acceptance. A write
    // is committed at acceptance, and CPU reset never clears RAM.
    always_ff @(posedge clk) begin
        if (reset) begin
            resp_valid <= 1'b0;
            resp_error <= '0;
            resp_data <= '0;
        end else begin
            resp_valid <= req_valid && req_ready;
            if (req_valid && req_ready) begin
                resp_error <= address_error;
                if (address_error == 0) begin
                    if (req_write)
                        words[req_address[13:1]] <= req_data;
                    else
                        resp_data <= words[req_address[13:1]];
                end
            end
        end
    end
endmodule
