module div_16bit(
    input  wire [15:0] A,
    input  wire [7:0]  B,
    output wire [15:0] result,
    output wire [15:0] odd
);
    reg [15:0] a_reg;
    reg [7:0]  b_reg;
    reg [15:0] result_r;
    reg [15:0] odd_r;
    reg [15:0] rem;
    reg [15:0] tmp;
    integer i;

    always @(*) begin
        a_reg = A;
        b_reg = B;
    end

    always @(*) begin
        rem = 16'd0;
        result_r = 16'd0;
        tmp = 16'd0;
        for (i = 15; i >= 0; i = i - 1) begin
            tmp = {rem[14:0], a_reg[i]};
            if (tmp >= {8'd0, b_reg}) begin
                rem = tmp - {8'd0, b_reg};
                result_r[i] = 1'b1;
            end else begin
                rem = tmp;
                result_r[i] = 1'b0;
            end
        end
        odd_r = rem;
    end

    assign result = result_r;
    assign odd = odd_r;
endmodule
