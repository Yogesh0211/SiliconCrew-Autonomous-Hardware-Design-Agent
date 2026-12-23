module adder_pipe_64bit(
    input clk,
    input rst_n,
    input i_en,
    input [63:0] adda,
    input [63:0] addb,
    output reg [64:0] result,
    output reg o_en
);
    reg [2:0] en;
    reg [63:16] a1, b1;
    reg [63:32] a2, b2;
    reg [63:48] a3, b3;
    reg [16:0] s1;
    reg [32:0] s2;
    reg [48:0] s3;

    wire [16:0] c1 = {1'b0, a1[31:16]} + {1'b0, b1[31:16]} + {16'b0, s1[16]};
    wire [16:0] c2 = {1'b0, a2[47:32]} + {1'b0, b2[47:32]} + {16'b0, s2[32]};
    wire [16:0] c3 = {1'b0, a3[63:48]} + {1'b0, b3[63:48]} + {16'b0, s3[48]};

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            en <= 3'b0;
            a1 <= 0; b1 <= 0; a2 <= 0; b2 <= 0; a3 <= 0; b3 <= 0;
            s1 <= 0; s2 <= 0; s3 <= 0;
            result <= 65'b0;
            o_en <= 1'b0;
        end else begin
            en <= {en[1:0], i_en};
            // stage 1
            s1 <= {1'b0, adda[15:0]} + {1'b0, addb[15:0]};
            a1 <= adda[63:16]; b1 <= addb[63:16];
            // stage 2
            s2 <= {c1, s1[15:0]};
            a2 <= a1[63:32]; b2 <= b1[63:32];
            // stage 3
            s3 <= {c2, s2[31:0]};
            a3 <= a2[63:48]; b3 <= b2[63:48];
            // stage 4
            result <= {c3, s3[47:0]};
            o_en <= en[2];
        end
    end
endmodule
