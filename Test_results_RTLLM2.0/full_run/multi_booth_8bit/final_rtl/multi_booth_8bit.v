module multi_booth_8bit (p, rdy, clk, reset, a, b);
  input clk, reset;
  input [7:0] a, b;
  output [15:0] p;
  output rdy;
  reg [15:0] p;
  reg [15:0] multiplier;
  reg [15:0] multiplicand;
  reg rdy;
  reg [4:0] ctr;

  // Control/accumulator: asynchronous reset.
  always @(posedge clk or posedge reset) begin
    if (reset) begin
      rdy <= 1'b0;
      p <= 16'd0;
      ctr <= 5'd0;
    end else begin
      if (ctr < 5'd16) begin
        if (multiplier[ctr[3:0]]) p <= p + multiplicand;
        ctr <= ctr + 5'd1;
      end else begin
        rdy <= 1'b1;
      end
    end
  end

  // Operand registers: data-dependent load while reset is high
  // (a data-dependent asynchronous load is not mappable to sky130 flops).
  always @(posedge clk) begin
    if (reset) begin
      multiplier <= {{8{a[7]}}, a};
      multiplicand <= {{8{b[7]}}, b};
    end else if (ctr < 5'd16) begin
      multiplicand <= multiplicand << 1;
    end
  end
endmodule
