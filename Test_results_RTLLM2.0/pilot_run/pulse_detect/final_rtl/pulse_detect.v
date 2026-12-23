module pulse_detect(
    input  clk,
    input  rst_n,
    input  data_in,
    output reg data_out
);
    localparam S0 = 2'd0, S1 = 2'd1, S2 = 2'd2, S3 = 2'd3;
    reg [1:0] state;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            state    <= S0;
            data_out <= 1'b0;
        end else begin
            data_out <= 1'b0;
            case (state)
                S0: state <= data_in ? S0 : S1;
                S1: state <= data_in ? S2 : S1;
                S2: begin
                    if (data_in) state <= S3;
                    else begin
                        state    <= S1;
                        data_out <= 1'b1;
                    end
                end
                S3: state <= data_in ? S3 : S1;
                default: state <= S0;
            endcase
        end
    end
endmodule
