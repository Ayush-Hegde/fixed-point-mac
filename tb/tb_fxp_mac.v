`timescale 1ns / 1ps

module tb_fxp_mac;

    parameter CFG      = 1;
    parameter DATA_W   = 8;
    parameter FRAC_W   = 7;
    parameter ACC_W    = 20;
    parameter ROUND_EN = 1;
    parameter SAT_EN   = 1;
    parameter BASELINE = 0;
    parameter REQ_PIPE = 0;
    parameter DUMP     = 0;

    localparam DEPTH = 8192;

    reg                      clk = 1'b0;
    reg                      rst_n = 1'b0;
    reg                      clear = 1'b0;
    reg                      valid_in = 1'b0;
    reg signed [DATA_W-1:0]  a = 0;
    reg signed [DATA_W-1:0]  b = 0;
    wire signed [ACC_W-1:0]  acc_out;
    wire signed [DATA_W-1:0] y_out;
    wire                     valid_out;
    wire                     overflow;

    reg [DATA_W-1:0] a_mem   [0:DEPTH-1];
    reg [DATA_W-1:0] b_mem   [0:DEPTH-1];
    reg [1:0]        ctl_mem [0:DEPTH-1];
    reg [ACC_W-1:0]  acc_mem [0:DEPTH-1];
    reg [DATA_W-1:0] y_mem   [0:DEPTH-1];
    reg              ovf_mem [0:DEPTH-1];

    reg [8*64-1:0] fname;
    integer i, idx, n_exp, out_file;
    integer pass_count, fail_count, ovf_count;
    integer cycle, first_in, first_out;

`ifdef NETLIST_BASE
    mac_baseline dut (.clk(clk), .rst_n(rst_n), .clear(clear), .valid_in(valid_in),
        .a(a), .b(b), .acc_out(acc_out), .y_out(y_out), .valid_out(valid_out), .overflow(overflow));
`elsif NETLIST
    fxp_mac dut (.clk(clk), .rst_n(rst_n), .clear(clear), .valid_in(valid_in),
        .a(a), .b(b), .acc_out(acc_out), .y_out(y_out), .valid_out(valid_out), .overflow(overflow));
`else
    generate
        if (BASELINE) begin : g
            mac_baseline #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ACC_W(ACC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN))
            dut (.clk(clk), .rst_n(rst_n), .clear(clear), .valid_in(valid_in),
                .a(a), .b(b), .acc_out(acc_out), .y_out(y_out), .valid_out(valid_out), .overflow(overflow));
        end else begin : g
            fxp_mac #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ACC_W(ACC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN), .REQ_PIPE(REQ_PIPE))
            dut (.clk(clk), .rst_n(rst_n), .clear(clear), .valid_in(valid_in),
                .a(a), .b(b), .acc_out(acc_out), .y_out(y_out), .valid_out(valid_out), .overflow(overflow));
        end
    endgenerate
`endif

    always #5 clk = ~clk;

    always @(posedge clk) cycle <= cycle + 1;

    initial begin
        cycle = 0;
        idx = 0;
        pass_count = 0;
        fail_count = 0;
        ovf_count = 0;
        first_in = -1;
        first_out = -1;

        $sformat(fname, "../vectors/mac_C%0d_a.hex", CFG);
        $readmemh(fname, a_mem);
        $sformat(fname, "../vectors/mac_C%0d_b.hex", CFG);
        $readmemh(fname, b_mem);
        $sformat(fname, "../vectors/mac_C%0d_ctl.hex", CFG);
        $readmemh(fname, ctl_mem);
        $sformat(fname, "../vectors/mac_C%0d_acc.hex", CFG);
        $readmemh(fname, acc_mem);
        $sformat(fname, "../vectors/mac_C%0d_R%0dS%0d_y.hex", CFG, ROUND_EN, SAT_EN);
        $readmemh(fname, y_mem);
        $sformat(fname, "../vectors/mac_C%0d_R%0dS%0d_ovf.hex", CFG, ROUND_EN, SAT_EN);
        $readmemh(fname, ovf_mem);

        n_exp = 0;
        while (acc_mem[n_exp] !== {ACC_W{1'bx}}) n_exp = n_exp + 1;

        out_file = $fopen("rtl_out.txt", "w");
        if (DUMP) begin
            $dumpfile("wave.vcd");
            $dumpvars(2, tb_fxp_mac);
        end

        repeat (20) @(posedge clk);
        #1 rst_n = 1'b1;
        repeat (2) @(posedge clk);

        i = 0;
        while (ctl_mem[i] !== 2'bxx) begin
            #1;
            a = a_mem[i];
            b = b_mem[i];
            valid_in = ctl_mem[i][0];
            clear = ctl_mem[i][1];
            if (valid_in && first_in < 0) first_in = cycle;
            @(posedge clk);
            i = i + 1;
        end
        #1;
        valid_in = 1'b0;
        clear = 1'b0;
        repeat (10) @(posedge clk);

        $fclose(out_file);
        $display("Config C%0d: DATA_W=%0d FRAC_W=%0d ACC_W=%0d ROUND_EN=%0d SAT_EN=%0d BASELINE=%0d REQ_PIPE=%0d",
                 CFG, DATA_W, FRAC_W, ACC_W, ROUND_EN, SAT_EN, BASELINE, REQ_PIPE);
        $display("Latency: %0d cycles", first_out - first_in);
        $display("Overflow flag raised: %0d times", ovf_count);
        if (fail_count == 0 && pass_count == n_exp && n_exp > 0)
            $display("TEST PASSED: %0d/%0d", pass_count, n_exp);
        else
            $display("TEST FAILED: %0d passed, %0d failed, %0d expected", pass_count, fail_count, n_exp);
        $finish;
    end

    always @(negedge clk) begin
        if (valid_out === 1'b1) begin
            if (first_out < 0) first_out = cycle;
            if (acc_out === acc_mem[idx] && y_out === y_mem[idx] && overflow === ovf_mem[idx])
                pass_count = pass_count + 1;
            else begin
                fail_count = fail_count + 1;
                $display("Mismatch at output %0d: acc=%h want %h, y=%h want %h, ovf=%b want %b",
                         idx, acc_out, acc_mem[idx], y_out, y_mem[idx], overflow, ovf_mem[idx]);
            end
            if (overflow) ovf_count = ovf_count + 1;
            $fwrite(out_file, "%0d %0d %0d\n", acc_out, y_out, overflow);
            idx = idx + 1;
        end
    end

endmodule
