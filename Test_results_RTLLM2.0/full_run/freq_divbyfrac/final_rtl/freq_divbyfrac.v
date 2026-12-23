module freq_divbyfrac(
    input  clk,
    input  rst_n,
    output clk_div
);
    parameter MUL2_DIV_CLK = 7;

    reg [2:0] cnt;
    reg clk_p, clk_n;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) cnt <= 3'd0;
        else if (cnt == MUL2_DIV_CLK - 1) cnt <= 3'd0;
        else cnt <= cnt + 3'd1;
    end

    // high during cnt==0 and cnt==4 (one full cycle each)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) clk_p <= 1'b0;
        else clk_p <= (cnt == MUL2_DIV_CLK - 1) || (cnt == 3);
    end

    // high from half cycle after cnt==0 and cnt==3 for one cycle
    always @(negedge clk or negedge rst_n) begin
        if (!rst_n) clk_n <= 1'b0;
        else clk_n <= (cnt == 0) || (cnt == 3);
    end

    assign clk_div = clk_p | clk_n;
endmodule
