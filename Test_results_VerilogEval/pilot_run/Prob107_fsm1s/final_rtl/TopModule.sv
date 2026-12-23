module TopModule(
    input  clk,
    input  reset,
    input  in,
    output out
);
    // state: 1 = B (out=1), 0 = A (out=0)
    reg state;
    always @(posedge clk) begin
        if (reset) state <= 1'b1;
        else       state <= state ^ ~in;
    end
    assign out = state;
endmodule
