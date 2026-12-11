set root  [file normalize [file join [file dirname [info script]] ..]]
set build [file join $root build_impl]
if {[info exists ::only]} { append build _[join $::only _] }
set rep   [file join $root results reports]
set logs  [file join $root results sim_logs]
set part  xc7z020clg400-1
file mkdir $build $rep $logs
cd $build

proc tool {name args} {
    if {$::tcl_platform(platform) eq "windows"} {
        return [exec $::env(COMSPEC) /c $name.bat {*}$args]
    }
    return [exec $name {*}$args]
}

proc write_lines {file lines} {
    set f [open $file w]
    puts $f [join $lines "\n"]
    close $f
}

proc implement {top period generics extra} {
    global part
    close_project -quiet
    create_project -in_memory -part $part
    read_verilog [glob ../rtl/*.v]
    read_xdc -mode out_of_context ../constraints/timing.xdc
    set args {}
    foreach g $generics { lappend args -generic $g }
    synth_design -top $top -part $part -mode out_of_context {*}$args {*}$extra
    if {$period != 10.0} { create_clock -period $period -name clk [get_ports clk] }
    set_property HD.CLK_SRC BUFGCTRL_X0Y0 [get_ports clk]
    opt_design
    place_design
    phys_opt_design
    route_design
    return [get_property SLACK [get_timing_paths -setup]]
}

proc netlist_sim {name tb params} {
    global logs
    write_verilog -force -mode funcsim netlist.v
    tool xvlog -d [expr {[string match base* $name] ? "NETLIST_BASE" : "NETLIST"}] netlist.v ../tb/$tb.v $::env(XILINX_VIVADO)/data/verilog/src/glbl.v
    set lines {}
    foreach {k v} $params { lappend lines "-generic_top \"$k=$v\"" }
    write_lines elab.f $lines
    tool xelab work.$tb work.glbl -L unisims_ver -L secureip -s sim_net -timescale 1ns/1ps -debug typical -f elab.f
    write_lines saif.tcl [list "open_saif raw.saif" "current_scope dut" \n        "log_saif \[get_objects -r *\]" "run all" "close_saif" "quit"]
    set out [tool xsim sim_net -tclbatch saif.tcl]
    regsub -all {ECHO is off\.\r?\n} $out {} out
    write_lines $logs/netlist_$name.log [list $out]
    regexp {TEST (PASSED|FAILED)[^\n]*} $out verdict
    set f [open raw.saif r]
    set text [read $f]
    close $f
    regsub {INSTANCE +tb_\S*} $text "INSTANCE $tb" text
    write_lines activity.saif [list $text]
    return $verdict
}

set designs {
    {mac_C1       fxp_mac      8  7  20 0 {}}
    {mac_C2       fxp_mac      16 15 36 0 {}}
    {mac_C1_pipe  fxp_mac      8  7  20 1 {}}
    {mac_C2_pipe  fxp_mac      16 15 36 1 {}}
    {mac_C1_lut   fxp_mac      8  7  20 0 {-max_dsp 0}}
    {mac_C2_lut   fxp_mac      16 15 36 0 {-max_dsp 0}}
    {base_C1      mac_baseline 8  7  20 0 {}}
    {base_C2      mac_baseline 16 15 36 0 {}}
    {fir_C1       fir_filter   8  7  20 0 {}}
    {fir_C2       fir_filter   16 15 36 0 {}}
}

foreach d $designs {
    lassign $d name top w f acc pipe extra
    if {[info exists ::only] && [lsearch $::only $name] < 0} { continue }
    set cfg [expr {$w == 8 ? 1 : 2}]
    set generics [list DATA_W=$w FRAC_W=$f ACC_W=$acc]
    if {$top eq "fir_filter"} {
        lappend generics "COEFF_FILE=\"../vectors/coeffs_C$cfg.hex\""
        set tb tb_fir_filter
        set params [list CFG $cfg DATA_W $w FRAC_W $f]
    } else {
        if {$pipe} { lappend generics REQ_PIPE=1 }
        set tb tb_fxp_mac
        set params [list CFG $cfg DATA_W $w FRAC_W $f ACC_W $acc BASELINE [expr {$top eq "mac_baseline"}]]
    }

    implement $top 10.0 $generics $extra
    report_utilization -file $rep/${name}_util.rpt
    write_checkpoint -force $name.dcp
    set verdict [netlist_sim $name $tb $params]
    read_saif -strip_path $tb/dut activity.saif
    report_power -file $rep/${name}_power.rpt -xpe $build/power.xpe
    file copy -force power.xpe $rep/${name}_power.xpe

    if {$top ne "fir_filter"} {
        lappend generics BASELINE=[expr {$top eq "mac_baseline"}]
        set top mac_harness
    }
    set rows {}
    set period 10.0
    set failed 0.0
    for {set i 0} {$i <= 8} {incr i} {
        set period [expr {round($period * 1000) / 1000.0}]
        set wns [implement $top $period $generics $extra]
        lappend rows "$name,$i,[format %.3f $period],[format %.3f $wns]"
        if {$i == 0} {
            report_timing_summary -file $rep/${name}_timing.rpt
            set nominal $wns
        }
        if {$wns >= 0} {
            report_timing_summary -file $rep/${name}_fmax_timing.rpt
            set best $period
            set best_wns $wns
        } else {
            set failed $period
        }
        if {$best - $failed < 0.06} { break }
        if {$failed > 0} {
            set period [expr {($best + $failed) / 2}]
        } else {
            set period [expr {$period - max($wns, 0.05)}]
        }
    }
    write_lines $rep/${name}_search.csv $rows
    write_lines $rep/${name}_fmax.csv [list "$name,[format %.3f $nominal],[format %.3f $best],[format %.3f $best_wns],[format %.2f [expr {1000.0 / $best}]],$verdict"]
    puts "DONE $name $verdict period=$best"
}

foreach {kind header} {
    fmax   design,nominal_wns_ns,best_period_ns,best_wns_ns,fmax_mhz,netlist_sim
    search design,iteration,period_ns,wns_ns
} {
    set rows [list $header]
    foreach d $designs {
        set file $rep/[lindex $d 0]_$kind.csv
        if {[file exists $file]} {
            set f [open $file r]
            lappend rows [string trim [read $f]]
            close $f
        }
    }
    write_lines $rep/summary_$kind.csv $rows
}
cd $root
