module CLA16(A, B, Cin, S, Cout);
    input [15:0] A;
    input [15:0] B;
    input Cin;
    output [15:0] S;
    output Cout;

    wire [15:0] G = A & B;
    wire [15:0] P = A ^ B;
    wire [16:0] C;
    assign C[0] = Cin;
    genvar i;
    generate
        for (i = 0; i < 16; i = i + 1) begin : g_c
            // fully expanded lookahead: C[i+1] = G[i] | P[i]G[i-1] | ... | P[i..0]Cin
            wire [i+1:0] terms;
            assign terms[0] = G[i];
            if (i > 0) begin : g_t
                genvar j;
                for (j = 1; j <= i; j = j + 1) begin : g_j
                    assign terms[j] = G[i-j] & (&P[i:i-j+1]);
                end
            end
            assign terms[i+1] = Cin & (&P[i:0]);
            assign C[i+1] = |terms;
        end
    endgenerate
    assign S = P ^ C[15:0];
    assign Cout = C[16];
endmodule

module adder_32bit(A, B, S, C32);
    input [32:1] A;
    input [32:1] B;
    output [32:1] S;
    output C32;
    wire c16;
    CLA16 u_lo(.A(A[16:1]),  .B(B[16:1]),  .Cin(1'b0), .S(S[16:1]),  .Cout(c16));
    CLA16 u_hi(.A(A[32:17]), .B(B[32:17]), .Cin(c16),  .S(S[32:17]), .Cout(C32));
endmodule
