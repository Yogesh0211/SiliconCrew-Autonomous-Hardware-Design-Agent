module dual_port_RAM #(parameter DEPTH = 16, parameter WIDTH = 8)(
    input wclk,
    input wenc,
    input [$clog2(DEPTH)-1:0] waddr,
    input [WIDTH-1:0] wdata,
    input rclk,
    input renc,
    input [$clog2(DEPTH)-1:0] raddr,
    output reg [WIDTH-1:0] rdata
);
    reg [WIDTH-1:0] RAM_MEM [0:DEPTH-1];

    always @(posedge wclk) begin
        if (wenc)
            RAM_MEM[waddr] <= wdata;
    end

    always @(posedge rclk) begin
        if (renc)
            rdata <= RAM_MEM[raddr];
    end
endmodule

module asyn_fifo #(parameter WIDTH = 8, parameter DEPTH = 16)(
    input wclk,
    input rclk,
    input wrstn,
    input rrstn,
    input winc,
    input rinc,
    input [WIDTH-1:0] wdata,
    output wfull,
    output rempty,
    output [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);

    reg  [AW:0] waddr_bin, raddr_bin;
    reg  [AW:0] wptr, rptr;
    reg  [AW:0] wptr_buff, rptr_buff;   // wptr synchronized into rclk / rptr into wclk
    reg  [AW:0] wptr_syn, rptr_syn;

    wire wen = winc & ~wfull;
    wire ren = rinc & ~rempty;

    wire [AW:0] waddr_bin_n = waddr_bin + {{AW{1'b0}}, wen};
    wire [AW:0] raddr_bin_n = raddr_bin + {{AW{1'b0}}, ren};

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            waddr_bin <= 0;
            wptr      <= 0;
        end else begin
            waddr_bin <= waddr_bin_n;
            wptr      <= waddr_bin_n ^ (waddr_bin_n >> 1);
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            raddr_bin <= 0;
            rptr      <= 0;
        end else begin
            raddr_bin <= raddr_bin_n;
            rptr      <= raddr_bin_n ^ (raddr_bin_n >> 1);
        end
    end

    // read pointer into write domain
    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            rptr_buff <= 0;
            rptr_syn  <= 0;
        end else begin
            rptr_buff <= rptr;
            rptr_syn  <= rptr_buff;
        end
    end

    // write pointer into read domain
    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            wptr_buff <= 0;
            wptr_syn  <= 0;
        end else begin
            wptr_buff <= wptr;
            wptr_syn  <= wptr_buff;
        end
    end

    assign wfull  = (wptr == {~rptr_syn[AW:AW-1], rptr_syn[AW-2:0]});
    assign rempty = (rptr == wptr_syn);

    dual_port_RAM #(.DEPTH(DEPTH), .WIDTH(WIDTH)) u_ram (
        .wclk(wclk), .wenc(wen), .waddr(waddr_bin[AW-1:0]), .wdata(wdata),
        .rclk(rclk), .renc(ren), .raddr(raddr_bin[AW-1:0]), .rdata(rdata)
    );
endmodule
