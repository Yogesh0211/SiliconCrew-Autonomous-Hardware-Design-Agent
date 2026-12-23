module fsm(
    input  IN,
    input  CLK,
    input  RST,
    output MATCH
);
    localparam S0 = 3'd0, S1 = 3'd1, S2 = 3'd2, S3 = 3'd3, S4 = 3'd4;
    reg [2:0] state, next;

    always @(posedge CLK or posedge RST) begin
        if (RST) state <= S0;
        else     state <= next;
    end

    always @(*) begin
        case (state)
            S0:      next = IN ? S1 : S0;
            S1:      next = IN ? S1 : S2;
            S2:      next = IN ? S1 : S3;
            S3:      next = IN ? S4 : S0;
            S4:      next = IN ? S1 : S2;
            default: next = S0;
        endcase
    end

    assign MATCH = ~RST & (state == S4) & IN;
endmodule
