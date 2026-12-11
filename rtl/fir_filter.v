`timescale 1ns / 1ps

module fir_filter #(
    parameter DATA_W     = 16,
    parameter FRAC_W     = 15,
    parameter TAPS       = 16,
    parameter TAP_W      = 4,
    parameter ACC_W      = 2 * DATA_W + TAP_W,
    parameter ROUND_EN   = 1,
    parameter SAT_EN     = 1,
    parameter COEFF_FILE = "coeffs_C2.hex"
) (
    input  wire                     clk,
    input  wire                     rst_n,
    input  wire signed [DATA_W-1:0] sample_in,
    input  wire                     sample_valid,
    output reg  signed [DATA_W-1:0] y_out,
    output reg                      y_valid,
    output reg                      overflow,
    output wire                     busy
);

    localparam IDLE        = 2'd0;
    localparam LOAD_SAMPLE = 2'd1;
    localparam MAC_LOOP    = 2'd2;
    localparam OUTPUT      = 2'd3;

    reg [1:0]               state;
    reg [TAP_W-1:0]         tap;
    reg signed [DATA_W-1:0] sample_r;
    reg [TAPS*DATA_W-1:0]   line;
    reg [2:0]               last_sr;

    (* rom_style = "distributed" *)
    reg signed [DATA_W-1:0] coeff [0:TAPS-1];

    initial $readmemh(COEFF_FILE, coeff);

    wire                     mac_valid = (state == MAC_LOOP);
    wire                     mac_clear = mac_valid && (tap == 0);
    wire                     mac_last  = mac_valid && (tap == TAPS - 1);
    wire signed [DATA_W-1:0] x_tap     = line[tap*DATA_W +: DATA_W];
    wire signed [DATA_W-1:0] h_tap     = coeff[tap];
    wire signed [DATA_W-1:0] mac_y;
    wire                     mac_ovf;

    assign busy = (state != IDLE);

    always @(posedge clk) begin
        if (!rst_n) begin
            state    <= IDLE;
            tap      <= 0;
            sample_r <= 0;
            line     <= 0;
            last_sr  <= 0;
            y_out    <= 0;
            y_valid  <= 1'b0;
            overflow <= 1'b0;
        end else begin
            y_valid <= 1'b0;
            last_sr <= {last_sr[1:0], mac_last};
            case (state)
                IDLE:
                    if (sample_valid) begin
                        sample_r <= sample_in;
                        state    <= LOAD_SAMPLE;
                    end
                LOAD_SAMPLE: begin
                    line  <= {line[(TAPS-1)*DATA_W-1:0], sample_r};
                    tap   <= 0;
                    state <= MAC_LOOP;
                end
                MAC_LOOP: begin
                    tap <= tap + 1'b1;
                    if (mac_last)
                        state <= OUTPUT;
                end
                OUTPUT:
                    if (last_sr[2]) begin
                        y_out    <= mac_y;
                        overflow <= mac_ovf;
                        y_valid  <= 1'b1;
                        state    <= IDLE;
                    end
            endcase
        end
    end

    fxp_mac #(
        .DATA_W(DATA_W),
        .FRAC_W(FRAC_W),
        .ACC_W(ACC_W),
        .ROUND_EN(ROUND_EN),
        .SAT_EN(SAT_EN)
    ) u_mac (
        .clk(clk),
        .rst_n(rst_n),
        .clear(mac_clear),
        .valid_in(mac_valid),
        .a(x_tap),
        .b(h_tap),
        .acc_out(),
        .y_out(mac_y),
        .valid_out(),
        .overflow(mac_ovf)
    );

endmodule
