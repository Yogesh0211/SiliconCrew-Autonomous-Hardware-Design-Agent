module freq_divbyodd #(
    parameter NUM_DIV = 5
) (
    input  clk,
    input  rst_n,
    output clk_div
);
    localparam HALF = NUM_DIV / 2;
    localparam CW = (NUM_DIV > 1) ? $clog2(NUM_DIV) : 1;

    reg [CW-1:0] cnt1, cnt2;
    reg clk_div1, clk_div2;

    wire [CW-1:0] nxt1 = (cnt1 == NUM_DIV - 1) ? {CW{1'b0}} : cnt1 + 1'b1;
    wire [CW-1:0] nxt2 = (cnt2 == NUM_DIV - 1) ? {CW{1'b0}} : cnt2 + 1'b1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt1     <= {CW{1'b0}};
            clk_div1 <= 1'b1;
        end else begin
            cnt1     <= nxt1;
            clk_div1 <= (nxt1 < HALF);
        end
    end

    always @(negedge clk or negedge rst_n) begin
        if (!rst_n) begin
            cnt2     <= {CW{1'b0}};
            clk_div2 <= 1'b1;
        end else begin
            cnt2     <= nxt2;
            clk_div2 <= (nxt2 < HALF);
        end
    end

    assign clk_div = clk_div1 | clk_div2;
endmodule
