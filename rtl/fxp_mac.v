`timescale 1ns / 1ps

(* use_dsp = "yes" *)
module fxp_mac #(
    parameter DATA_W   = 16,
    parameter FRAC_W   = 15,
    parameter ACC_W    = 36,
    parameter ROUND_EN = 1,
    parameter SAT_EN   = 1,
    parameter REQ_PIPE = 0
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

    reg signed [DATA_W-1:0]   a_r;
    reg signed [DATA_W-1:0]   b_r;
    reg signed [2*DATA_W-1:0] product;
    reg signed [ACC_W-1:0]    acc;
    reg [2:0]                 valid_sr;
    reg [1:0]                 clear_sr;

    wire signed [ACC_W-1:0] product_ext = product;
    wire signed [ACC_W-1:0] acc_base    = clear_sr[1] ? {ACC_W{1'b0}} : acc;

    always @(posedge clk) begin
        if (!rst_n) begin
            a_r      <= 0;
            b_r      <= 0;
            acc      <= 0;
            valid_sr <= 0;
            clear_sr <= 0;
        end else begin
            a_r      <= a;
            b_r      <= b;
            acc      <= acc_base + product_ext;
            valid_sr <= {valid_sr[1:0], valid_in};
            clear_sr <= {clear_sr[0], clear};
        end
    end

    always @(posedge clk) begin
        if (!valid_sr[0])
            product <= 0;
        else
            product <= a_r * b_r;
    end

    generate
        if (REQ_PIPE) begin : g_pipe
            reg signed [ACC_W-1:0] acc_r;
            reg                    valid_r;
            always @(posedge clk) begin
                acc_r   <= acc;
                valid_r <= rst_n & valid_sr[2];
            end
            assign acc_out   = acc_r;
            assign valid_out = valid_r;
        end else begin : g_comb
            assign acc_out   = acc;
            assign valid_out = valid_sr[2];
        end
    endgenerate

    requantizer #(
        .DATA_W(DATA_W),
        .FRAC_W(FRAC_W),
        .ACC_W(ACC_W),
        .ROUND_EN(ROUND_EN),
        .SAT_EN(SAT_EN),
        .REQ_PIPE(REQ_PIPE)
    ) u_requant (
        .clk(clk),
        .acc(acc),
        .y(y_out),
        .overflow(overflow)
    );

endmodule
