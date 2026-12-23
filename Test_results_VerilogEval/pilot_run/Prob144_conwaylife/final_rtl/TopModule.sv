module TopModule(
    input clk,
    input load,
    input [255:0] data,
    output reg [255:0] q
);
    reg [255:0] nxt;
    integer r, c, k;
    reg [3:0] cnt;
    integer rr, cc;
    always @(*) begin
        for (r = 0; r < 16; r = r + 1) begin
            for (c = 0; c < 16; c = c + 1) begin
                cnt = 4'd0;
                for (k = 0; k < 9; k = k + 1) begin
                    if (k != 4) begin
                        rr = (r + (k / 3) + 15) % 16;
                        cc = (c + (k % 3) + 15) % 16;
                        cnt = cnt + {3'b0, q[rr*16 + cc]};
                    end
                end
                case (cnt)
                    4'd2: nxt[r*16+c] = q[r*16+c];
                    4'd3: nxt[r*16+c] = 1'b1;
                    default: nxt[r*16+c] = 1'b0;
                endcase
            end
        end
    end
    always @(posedge clk) begin
        if (load) q <= data;
        else q <= nxt;
    end
endmodule
