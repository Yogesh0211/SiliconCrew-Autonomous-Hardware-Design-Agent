module radix2_div(
    input  wire        clk,
    input  wire        rst,
    input  wire        sign,
    input  wire [7:0]  dividend,
    input  wire [7:0]  divisor,
    input  wire        opn_valid,
    input  wire        res_ready,
    output reg         res_valid,
    output wire [15:0] result
);
    reg [7:0] rem;
    reg [7:0] q;
    reg [7:0] div_abs;
    reg       neg_q, neg_r;
    reg [3:0] cnt;
    reg       start_cnt;

    wire dn = sign & dividend[7];
    wire vn = sign & divisor[7];
    wire [7:0] abs_dividend = dn ? (~dividend + 8'd1) : dividend;
    wire [7:0] abs_divisor  = vn ? (~divisor  + 8'd1) : divisor;

    wire [8:0] t   = {rem, q[7]};
    wire [8:0] sub = t - {1'b0, div_abs};
    wire       ge  = ~sub[8];
    // t is 9 bits (rem<div so t<2*div<=510): sub[8]=1 means t<div (rem<=255 guarantees no wrap)
    wire [7:0] qo = neg_q ? (~q + 8'd1) : q;
    wire [7:0] ro = neg_r ? (~rem + 8'd1) : rem;
    assign result = {ro, qo};

    always @(posedge clk) begin
        if (rst) begin
            res_valid <= 1'b0;
            start_cnt <= 1'b0;
            cnt <= 4'd0;
            rem <= 8'd0;
            q <= 8'd0;
            div_abs <= 8'd0;
            neg_q <= 1'b0;
            neg_r <= 1'b0;
        end else begin
            if (start_cnt) begin
                rem <= ge ? sub[7:0] : t[7:0];
                q   <= {q[6:0], ge};
                if (cnt[2:0] == 3'd7) begin
                    cnt <= 4'd0;
                    start_cnt <= 1'b0;
                    res_valid <= 1'b1;
                end else begin
                    cnt <= cnt + 4'd1;
                end
            end else if (res_valid) begin
                if (res_ready) res_valid <= 1'b0;
            end else if (opn_valid) begin
                rem <= 8'd0;
                q <= abs_dividend;
                div_abs <= abs_divisor;
                neg_q <= dn ^ vn;
                neg_r <= dn;
                cnt <= 4'd0;
                start_cnt <= 1'b1;
            end
        end
    end
endmodule
