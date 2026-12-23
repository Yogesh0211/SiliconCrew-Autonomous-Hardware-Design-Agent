module LIFObuffer(
    input  [3:0] dataIn,
    input        RW,
    input        EN,
    input        Rst,
    input        Clk,
    output       EMPTY,
    output       FULL,
    output reg [3:0] dataOut
);
    reg [3:0] stack_mem [0:3];
    reg [2:0] SP;
    integer i;

    assign EMPTY = (SP == 3'd4);
    assign FULL  = (SP == 3'd0);

    initial begin
        SP = 3'd4;
        dataOut = 4'd0;
        for (i = 0; i < 4; i = i + 1) stack_mem[i] = 4'd0;
    end

    always @(posedge Clk) begin
        if (EN) begin
            if (Rst) begin
                SP <= 3'd4;
                dataOut <= 4'd0;
                for (i = 0; i < 4; i = i + 1) stack_mem[i] <= 4'd0;
            end else begin
                if (!RW && !FULL) begin
                    stack_mem[SP[1:0] - 2'd1] <= dataIn;
                    SP <= SP - 3'd1;
                end else if (RW && !EMPTY) begin
                    dataOut <= stack_mem[SP[1:0]];
                    stack_mem[SP[1:0]] <= 4'd0;
                    SP <= SP + 3'd1;
                end
            end
        end
    end
endmodule
