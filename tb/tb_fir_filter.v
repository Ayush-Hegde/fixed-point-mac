`timescale 1ns / 1ps

module tb_fir_filter;

    parameter CFG      = 1;
    parameter DATA_W   = 8;
    parameter FRAC_W   = 7;
    parameter ROUND_EN = 1;
    parameter SAT_EN   = 1;
    parameter DUMP     = 0;

    localparam SAMPLES = 1024;

    reg                      clk = 1'b0;
    reg                      rst_n = 1'b0;
    reg signed [DATA_W-1:0]  sample_in = 0;
    reg                      sample_valid = 1'b0;
    wire signed [DATA_W-1:0] y_out;
    wire                     y_valid;
    wire                     overflow;
    wire                     busy;

    reg [DATA_W-1:0] x_mem [0:SAMPLES-1];
    integer          exp_mem [0:SAMPLES-1];

    reg [8*64-1:0] fname;
    integer i, k, idx, code, exp_file, out_file;
    integer pass_count, fail_count, ovf_count;
    integer cycle, start_cycle, latency, lat_min, lat_max;

`ifdef NETLIST
    fir_filter dut (.clk(clk), .rst_n(rst_n), .sample_in(sample_in), .sample_valid(sample_valid),
        .y_out(y_out), .y_valid(y_valid), .overflow(overflow), .busy(busy));
`else
    generate
        if (CFG == 1) begin : g
            fir_filter #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN),
                .COEFF_FILE("../vectors/coeffs_C1.hex"))
            dut (.clk(clk), .rst_n(rst_n), .sample_in(sample_in), .sample_valid(sample_valid),
                .y_out(y_out), .y_valid(y_valid), .overflow(overflow), .busy(busy));
        end else begin : g
            fir_filter #(.DATA_W(DATA_W), .FRAC_W(FRAC_W), .ROUND_EN(ROUND_EN), .SAT_EN(SAT_EN),
                .COEFF_FILE("../vectors/coeffs_C2.hex"))
            dut (.clk(clk), .rst_n(rst_n), .sample_in(sample_in), .sample_valid(sample_valid),
                .y_out(y_out), .y_valid(y_valid), .overflow(overflow), .busy(busy));
        end
    endgenerate
`endif

    always #5 clk = ~clk;

    always @(posedge clk) cycle <= cycle + 1;

    initial begin
        cycle = 0;
        start_cycle = 0;
        idx = 0;
        pass_count = 0;
        fail_count = 0;
        ovf_count = 0;
        lat_min = 1000;
        lat_max = 0;

        $sformat(fname, "../vectors/fir_in_C%0d.hex", CFG);
        $readmemh(fname, x_mem);
        if (ROUND_EN)
            $sformat(fname, "../vectors/fir_exp_fixed_C%0d.txt", CFG);
        else
            $sformat(fname, "../vectors/fir_exp_fixed_C%0d_trunc.txt", CFG);
        exp_file = $fopen(fname, "r");
        for (k = 0; k < SAMPLES; k = k + 1)
            code = $fscanf(exp_file, "%d", exp_mem[k]);
        $fclose(exp_file);

        out_file = $fopen("rtl_out.txt", "w");
        if (DUMP) begin
            $dumpfile("wave.vcd");
            $dumpvars(2, tb_fir_filter);
        end

        repeat (20) @(posedge clk);
        #1 rst_n = 1'b1;
        repeat (2) @(posedge clk);

        for (i = 0; i < SAMPLES; i = i + 1) begin
            #1;
            sample_in = x_mem[i];
            sample_valid = 1'b1;
            start_cycle = cycle;
            @(posedge clk);
            #1 sample_valid = 1'b0;
            while (busy !== 1'b0) begin
                @(posedge clk);
                #1;
            end
            latency = y_valid ? cycle - start_cycle : -1;
            if (latency < lat_min) lat_min = latency;
            if (latency > lat_max) lat_max = latency;
        end
        repeat (5) @(posedge clk);

        $fclose(out_file);
        $display("Config C%0d: DATA_W=%0d FRAC_W=%0d ROUND_EN=%0d SAT_EN=%0d", CFG, DATA_W, FRAC_W, ROUND_EN, SAT_EN);
        $display("Latency sample_valid to y_valid: min %0d, max %0d cycles", lat_min, lat_max);
        $display("Overflow flag raised: %0d times", ovf_count);
        if (fail_count == 0 && pass_count == SAMPLES)
            $display("TEST PASSED: %0d/%0d", pass_count, SAMPLES);
        else
            $display("TEST FAILED: %0d passed, %0d failed, %0d expected", pass_count, fail_count, SAMPLES);
        $finish;
    end

    always @(negedge clk) begin
        if (y_valid === 1'b1) begin
            if (y_out === exp_mem[idx][DATA_W-1:0])
                pass_count = pass_count + 1;
            else begin
                fail_count = fail_count + 1;
                $display("Mismatch at sample %0d: y=%0d want %0d", idx, y_out, exp_mem[idx]);
            end
            if (overflow) ovf_count = ovf_count + 1;
            $fwrite(out_file, "%0d\n", y_out);
            idx = idx + 1;
        end
    end

endmodule
