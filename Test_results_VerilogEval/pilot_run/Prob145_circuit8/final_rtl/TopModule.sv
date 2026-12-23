module TopModule(input clock, input a, output reg p, output reg q);
  always @(*) if (clock) p = a;
  always @(*) if (!clock) q = p;
endmodule
