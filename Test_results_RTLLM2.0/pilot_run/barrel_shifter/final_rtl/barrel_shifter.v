module mux2X1(
    input  in0,
    input  in1,
    input  sel,
    output out
);
    assign out = sel ? in1 : in0;
endmodule

module barrel_shifter(
    input  [7:0] in,
    input  [2:0] ctrl,
    output [7:0] out
);
    wire [7:0] s1, s2;
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : st1
            if (i + 4 < 8) begin : g
                mux2X1 m(.in0(in[i]), .in1(in[i+4]), .sel(ctrl[2]), .out(s1[i]));
            end else begin : g
                mux2X1 m(.in0(in[i]), .in1(1'b0), .sel(ctrl[2]), .out(s1[i]));
            end
        end
        for (i = 0; i < 8; i = i + 1) begin : st2
            if (i + 2 < 8) begin : g
                mux2X1 m(.in0(s1[i]), .in1(s1[i+2]), .sel(ctrl[1]), .out(s2[i]));
            end else begin : g
                mux2X1 m(.in0(s1[i]), .in1(1'b0), .sel(ctrl[1]), .out(s2[i]));
            end
        end
        for (i = 0; i < 8; i = i + 1) begin : st3
            if (i + 1 < 8) begin : g
                mux2X1 m(.in0(s2[i]), .in1(s2[i+1]), .sel(ctrl[0]), .out(out[i]));
            end else begin : g
                mux2X1 m(.in0(s2[i]), .in1(1'b0), .sel(ctrl[0]), .out(out[i]));
            end
        end
    endgenerate
endmodule
