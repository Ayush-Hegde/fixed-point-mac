`timescale 1ns / 1ps

module mac_harness #(
    parameter DATA_W   = 16,
    parameter FRAC_W   = 15,
    parameter ACC_W    = 36,
    parameter ROUND_EN = 1,
    parameter SAT_EN   = 1,
    parameter BASELINE = 0,
    parameter REQ_PIPE = 0
) (
    input  wire                     clk,
    input  wire                     rst_n,
    input  wire                     clear,
    input  wire                     valid_in,
    input  wire signed [DATA_W-1:0] a,
    input  wire signed [DATA_W-1:0] b,
    output reg  signed [ACC_W-1:0]  acc_out,
    output reg  signed [DATA_W-1:0] y_out,
    output reg                      valid_out,
    output reg                      overflow
);

    (* dont_touch = "yes" *) reg                     rst_q;
    (* dont_touch = "yes" *) reg                     clear_q;
    (* dont_touch = "yes" *) reg                     valid_q;
    (* dont_touch = "yes" *) reg signed [DATA_W-1:0] a_q;
    (* dont_touch = "yes" *) reg signed [DATA_W-1:0] b_q;

    wire signed [ACC_W-1:0]  acc_w;
    wire signed [DATA_W-1:0] y_w;
    wire                     valid_w;
    wire                     overflow_w;

    always @(posedge clk) begin
        rst_q     <= rst_n;
        clear_q   <= clear;
        valid_q   <= valid_in;
        a_q       <= a;
        b_q       <= b;
        acc_out   <= acc_w;
        y_out     <= y_w;
        valid_out <= valid_w;
        overflow  <= overflow_w;
    end

    generate
        if (BASELINE) begin : g_base
            mac_baseline #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ACC_W(ACC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN))
            u_mac (.clk(clk), .rst_n(rst_q), .clear(clear_q), .valid_in(valid_q), .a(a_q), .b(b_q),
                .acc_out(acc_w), .y_out(y_w), .valid_out(valid_w), .overflow(overflow_w));
        end else begin : g_prop
            fxp_mac #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ACC_W(ACC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN), .REQ_PIPE(REQ_PIPE))
            u_mac (.clk(clk), .rst_n(rst_q), .clear(clear_q), .valid_in(valid_q), .a(a_q), .b(b_q),
                .acc_out(acc_w), .y_out(y_w), .valid_out(valid_w), .overflow(overflow_w));
        end
    endgenerate

endmodule
