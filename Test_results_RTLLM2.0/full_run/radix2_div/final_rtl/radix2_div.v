module radix2_div(
    input        clk,
    input        rst,
    input        sign,
    input  [7:0] dividend,
    input  [7:0] divisor,
    input        opn_valid,
    input        res_ready,
    output reg   res_valid,
    output [15:0] result
);

    reg [7:0]  dividend_save, divisor_save;
    reg [15:0] SR;
    reg [8:0]  NEG_DIVISOR;
    reg        start_cnt;
    reg [3:0]  cnt;

    wire [7:0] REMAINER = SR[15:8];
    wire [7:0] QUOTIENT = SR[7:0];

    wire [7:0] divident_abs = (sign & dividend[7]) ? (~dividend + 8'd1) : dividend;
    wire [8:0] divisor_abs  = (sign & divisor[7]) ? {1'b0, (~divisor + 8'd1)} : {1'b0, divisor};

    wire [7:0] remainer = (sign & dividend_save[7]) ? (~REMAINER + 8'd1) : REMAINER;
    wire [7:0] quotient = (sign & (dividend_save[7] ^ divisor_save[7])) ? (~QUOTIENT + 8'd1) : QUOTIENT;
    assign result = {remainer, quotient};

    wire       CO;
    wire [8:0] sub_result;
    assign {CO, sub_result} = {1'b0, SR[15:7]} + {1'b0, NEG_DIVISOR};
    wire [8:0] mux_result = CO ? sub_result : SR[15:7];

    always @(posedge clk) begin
        if (rst) begin
            SR <= 16'd0;
            dividend_save <= 8'd0;
            divisor_save <= 8'd0;
            NEG_DIVISOR <= 9'd0;
            cnt <= 4'd0;
            start_cnt <= 1'b0;
        end else if (~res_valid & opn_valid & ~start_cnt) begin
            dividend_save <= dividend;
            divisor_save <= divisor;
            SR <= {8'b0, divident_abs};
            NEG_DIVISOR <= -divisor_abs;
            cnt <= 4'd1;
            start_cnt <= 1'b1;
        end else if (start_cnt) begin
            if (cnt[3]) begin
                cnt <= 4'd0;
                start_cnt <= 1'b0;
                SR <= {mux_result[7:0], SR[6:0], CO};
            end else begin
                cnt <= cnt + 4'd1;
                SR <= {mux_result[7:0], SR[6:0], CO};
            end
        end
    end

    always @(posedge clk) begin
        if (rst)
            res_valid <= 1'b0;
        else if (start_cnt & cnt[3])
            res_valid <= 1'b1;
        else if (res_valid & res_ready)
            res_valid <= 1'b0;
    end
endmodule
