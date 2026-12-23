module fixed_point_subtractor #(
    parameter Q = 2,
    parameter N = 8
)(
    input  [N-1:0] a,
    input  [N-1:0] b,
    output [N-1:0] c
);
    reg [N-1:0] res;
    assign c = res;

    always @(*) begin
        if (a[N-1] == b[N-1]) begin
            res[N-2:0] = a[N-2:0] - b[N-2:0];
            res[N-1]   = a[N-1];
        end else begin
            res[N-2:0] = a[N-2:0] + b[N-2:0];
            res[N-1]   = a[N-1];
        end
        if (res[N-2:0] == 0)
            res[N-1] = 1'b0;
    end
endmodule
