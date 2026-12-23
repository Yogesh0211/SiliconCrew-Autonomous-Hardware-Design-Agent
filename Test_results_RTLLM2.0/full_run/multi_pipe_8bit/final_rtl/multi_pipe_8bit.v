module multi_pipe_8bit (
    input         clk,
    input         rst_n,
    input         mul_en_in,
    input  [7:0]  mul_a,
    input  [7:0]  mul_b,
    output        mul_en_out,
    output [15:0] mul_out
);
    reg [3:0]  mul_en_out_reg;
    reg [7:0]  mul_a_reg, mul_b_reg;
    reg [15:0] sum0, sum1, sum2, sum3;
    reg [15:0] mul_out_reg;

    wire [15:0] temp0 = mul_b_reg[0] ? ({8'b0, mul_a_reg} << 0) : 16'b0;
    wire [15:0] temp1 = mul_b_reg[1] ? ({8'b0, mul_a_reg} << 1) : 16'b0;
    wire [15:0] temp2 = mul_b_reg[2] ? ({8'b0, mul_a_reg} << 2) : 16'b0;
    wire [15:0] temp3 = mul_b_reg[3] ? ({8'b0, mul_a_reg} << 3) : 16'b0;
    wire [15:0] temp4 = mul_b_reg[4] ? ({8'b0, mul_a_reg} << 4) : 16'b0;
    wire [15:0] temp5 = mul_b_reg[5] ? ({8'b0, mul_a_reg} << 5) : 16'b0;
    wire [15:0] temp6 = mul_b_reg[6] ? ({8'b0, mul_a_reg} << 6) : 16'b0;
    wire [15:0] temp7 = mul_b_reg[7] ? ({8'b0, mul_a_reg} << 7) : 16'b0;

    assign mul_en_out = mul_en_out_reg[3];
    assign mul_out    = mul_en_out ? mul_out_reg : 16'b0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            mul_en_out_reg <= 4'b0;
            mul_a_reg <= 8'b0;
            mul_b_reg <= 8'b0;
            sum0 <= 16'b0; sum1 <= 16'b0; sum2 <= 16'b0; sum3 <= 16'b0;
            mul_out_reg <= 16'b0;
        end else begin
            mul_en_out_reg <= {mul_en_out_reg[2:0], mul_en_in};
            if (mul_en_in) begin
                mul_a_reg <= mul_a;
                mul_b_reg <= mul_b;
            end
            sum0 <= temp0 + temp1;
            sum1 <= temp2 + temp3;
            sum2 <= temp4 + temp5;
            sum3 <= temp6 + temp7;
            mul_out_reg <= (sum0 + sum1) + (sum2 + sum3);
        end
    end
endmodule
