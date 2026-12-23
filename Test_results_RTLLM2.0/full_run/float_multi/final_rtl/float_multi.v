module float_multi(
    input clk,
    input rst,
    input [31:0] a,
    input [31:0] b,
    output reg [31:0] z
);
    reg [2:0] counter;
    reg [31:0] a_r, b_r;

    // combinational multiply of latched operands
    reg [31:0] res;
    reg [23:0] ma, mb;
    integer ea, eb, e, sh, i;
    reg [47:0] p;
    reg [47:0] shifted;
    reg [47:0] lost;
    reg [24:0] mant;
    reg g, st, sgn;
    reg a_nan, b_nan, a_inf, b_inf, a_zero, b_zero;

    always @* begin
        sgn    = a_r[31] ^ b_r[31];
        a_nan  = (a_r[30:23] == 8'hFF) && (a_r[22:0] != 0);
        b_nan  = (b_r[30:23] == 8'hFF) && (b_r[22:0] != 0);
        a_inf  = (a_r[30:23] == 8'hFF) && (a_r[22:0] == 0);
        b_inf  = (b_r[30:23] == 8'hFF) && (b_r[22:0] == 0);
        a_zero = (a_r[30:0] == 0) || (a_r[30:23] == 0 && a_r[22:0] == 0);
        b_zero = (b_r[30:0] == 0);
        ma = {(a_r[30:23] != 0), a_r[22:0]};
        mb = {(b_r[30:23] != 0), b_r[22:0]};
        ea = (a_r[30:23] == 0) ? -126 : (a_r[30:23] - 127);
        eb = (b_r[30:23] == 0) ? -126 : (b_r[30:23] - 127);
        for (i = 0; i < 23; i = i + 1) begin
            if (!ma[23]) begin ma = ma << 1; ea = ea - 1; end
            if (!mb[23]) begin mb = mb << 1; eb = eb - 1; end
        end
        p = ma * mb;
        e = ea + eb;
        if (p[47]) e = e + 1;
        else p = p << 1;
        // p[47] set; value = p/2^47 * 2^e
        sh = 0;
        if (e < -126) sh = -126 - e;
        if (sh > 49) sh = 49;
        shifted = p >> sh;
        lost = p << (48 - sh);
        if (sh == 0) lost = 0;
        if (sh > 0) e = -126;
        mant = {1'b0, shifted[47:24]};
        g = shifted[23];
        st = (shifted[22:0] != 0) || (lost != 0);
        if (g && (st || mant[0])) mant = mant + 1;
        if (mant[24]) begin mant = mant >> 1; e = e + 1; end

        if (a_nan || b_nan || (a_inf && b_zero) || (b_inf && a_zero))
            res = 32'hFFC00000;
        else if (a_inf || b_inf)
            res = {sgn, 8'hFF, 23'd0};
        else if (a_zero || b_zero)
            res = {sgn, 31'd0};
        else if (e + 127 >= 255)
            res = {sgn, 8'hFF, 23'd0};
        else if (mant[23])
            res = {sgn, e[7:0] + 8'd127, mant[22:0]};
        else
            res = {sgn, 8'h00, mant[22:0]};
    end

    always @(posedge clk) begin
        if (rst) begin
            counter <= 3'd0;
            z <= 32'd0;
            a_r <= 32'd0;
            b_r <= 32'd0;
        end else begin
            case (counter)
                3'd0: begin a_r <= a; b_r <= b; counter <= 3'd1; end
                3'd4: begin z <= res; counter <= 3'd5; end
                3'd5: counter <= 3'd0;
                default: counter <= counter + 3'd1;
            endcase
        end
    end
endmodule
