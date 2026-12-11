`timescale 1ns / 1ps

(* use_dsp = "yes" *)
module mac_baseline #(
    parameter DATA_W   = 16,
    parameter FRAC_W   = 15,
    parameter ACC_W    = 36,
    parameter ROUND_EN = 1,
    parameter SAT_EN   = 1
) (
    input  wire                     clk,
    input  wire                     rst_n,
    input  wire                     clear,
    input  wire                     valid_in,
    input  wire signed [DATA_W-1:0] a,
    input  wire signed [DATA_W-1:0] b,
    output wire signed [ACC_W-1:0]  acc_out,
    output wire signed [DATA_W-1:0] y_out,
    output wire                     valid_out,
    output wire                     overflow
);

    reg signed [ACC_W-1:0] acc;
    reg                    valid_r;

    wire signed [2*DATA_W-1:0] product     = a * b;
    wire signed [ACC_W-1:0]    product_ext = product;
    wire signed [ACC_W-1:0]    acc_base    = clear ? {ACC_W{1'b0}} : acc;

    always @(posedge clk) begin
        if (!rst_n || (clear && !valid_in))
            acc <= 0;
        else if (valid_in)
            acc <= acc_base + product_ext;
    end

    always @(posedge clk) begin
        if (!rst_n)
            valid_r <= 1'b0;
        else
            valid_r <= valid_in;
    end

    assign acc_out   = acc;
    assign valid_out = valid_r;

    requantizer #(
        .DATA_W(DATA_W),
        .FRAC_W(FRAC_W),
        .ACC_W(ACC_W),
        .ROUND_EN(ROUND_EN),
        .SAT_EN(SAT_EN)
    ) u_requant (
        .clk(clk),
        .acc(acc),
        .y(y_out),
        .overflow(overflow)
    );

endmodule
