module sm16_address_check (
    input  logic [15:0] address,
    output logic [1:0]  error
);
    // Alignment takes precedence when both checks fail.
    assign error = address[0] ? 2'd1 : (|address[15:14] ? 2'd2 : 2'd0);
endmodule
