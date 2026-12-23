module multi_pipe_4bit #(parameter size = 4)(
    input clk,
    input rst_n,
    input [size-1:0] mul_a,
    input [size-1:0] mul_b,
    output reg [2*size-1:0] mul_out
);
    wire [2*size-1:0] a_ext = {{size{1'b0}}, mul_a};
    wire [2*size-1:0] pp0 = mul_b[0] ? (a_ext << 0) : {2*size{1'b0}};
    wire [2*size-1:0] pp1 = mul_b[1] ? (a_ext << 1) : {2*size{1'b0}};
    wire [2*size-1:0] pp2 = mul_b[2] ? (a_ext << 2) : {2*size{1'b0}};
    wire [2*size-1:0] pp3 = mul_b[3] ? (a_ext << 3) : {2*size{1'b0}};

    reg [2*size-1:0] sum0, sum1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum0    <= 0;
            sum1    <= 0;
            mul_out <= 0;
        end else begin
            sum0    <= pp0 + pp1;
            sum1    <= pp2 + pp3;
            mul_out <= sum0 + sum1;
        end
    end
endmodule
