module adder_bcd(
    input  [3:0] A,
    input  [3:0] B,
    input        Cin,
    output [3:0] Sum,
    output       Cout
);
    wire [4:0] bin = {1'b0, A} + {1'b0, B} + {4'b0, Cin};
    wire       gt9 = (bin > 5'd9);
    wire [4:0] cor = gt9 ? (bin + 5'd6) : bin;
    assign Sum  = cor[3:0];
    assign Cout = gt9;
endmodule
