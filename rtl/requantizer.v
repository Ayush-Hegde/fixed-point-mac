`timescale 1ns / 1ps

(* use_dsp = "no" *)
module requantizer #(
    parameter DATA_W   = 16,
    parameter FRAC_W   = 15,
    parameter ACC_W    = 36,
    parameter ROUND_EN = 1,
    parameter SAT_EN   = 1,
    parameter REQ_PIPE = 0
) (
    input  wire                     clk,
    input  wire signed [ACC_W-1:0]  acc,
    output wire signed [DATA_W-1:0] y,
    output wire                     overflow
);

    localparam SHIFT_W = ACC_W + 1 - FRAC_W;

    wire signed [ACC_W:0] rounded;
    wire [SHIFT_W-1:0]    shifted;

    generate
        if (ROUND_EN) begin : g_round
            localparam signed [ACC_W:0] HALF = {{ACC_W{1'b0}}, 1'b1} << (FRAC_W - 1);
            assign rounded = acc + HALF;
        end else begin : g_trunc
            assign rounded = acc;
        end
    endgenerate

    generate
        if (REQ_PIPE) begin : g_pipe
            reg [SHIFT_W-1:0] shifted_r;
            always @(posedge clk) shifted_r <= rounded[ACC_W:FRAC_W];
            assign shifted = shifted_r;
        end else begin : g_comb
            assign shifted = rounded[ACC_W:FRAC_W];
        end
    endgenerate

    wire [SHIFT_W-DATA_W:0] upper   = shifted[SHIFT_W-1:DATA_W-1];
    wire                    sign    = shifted[SHIFT_W-1];

    assign overflow = (|upper) & ~(&upper);

    generate
        if (SAT_EN) begin : g_sat
            assign y = overflow ? {sign, {(DATA_W-1){~sign}}} : shifted[DATA_W-1:0];
        end else begin : g_wrap
            assign y = shifted[DATA_W-1:0];
        end
    endgenerate

endmodule
