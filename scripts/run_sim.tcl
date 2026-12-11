set root  [file normalize [file join [file dirname [info script]] ..]]
set build [file join $root build_sim]
set res   [file join $root results]
file mkdir $build $res/sim_logs $res/rtl_outputs $res/waveforms
cd $build

proc tool {name args} {
    if {$::tcl_platform(platform) eq "windows"} {
        return [exec $::env(COMSPEC) /c $name.bat {*}$args]
    }
    return [exec $name {*}$args]
}

proc write_args {file lines} {
    set f [open $file w]
    puts $f [join $lines "\n"]
    close $f
}

proc simulate {tb name log_name params dump} {
    global res
    set lines {}
    foreach {k v} $params { lappend lines "-generic_top \"$k=$v\"" }
    if {$dump} { lappend lines "-generic_top \"DUMP=1\"" }
    write_args elab.f $lines
    tool xelab work.$tb -s sim_$name -timescale 1ns/1ps -debug typical -f elab.f
    set out [tool xsim sim_$name -R]
    regsub -all {ECHO is off\.\s+} $out {} out
    set f [open $res/sim_logs/$log_name.log w]
    puts $f $out
    close $f
    file copy -force rtl_out.txt $res/rtl_outputs/$log_name.txt
    if {$dump} { file copy -force wave.vcd $res/waveforms/$log_name.vcd }
    regexp {TEST (PASSED|FAILED)[^\n]*} $out verdict
    puts [format "%-28s %s" $log_name $verdict]
    if {![string match "TEST PASSED*" $verdict]} { error "$log_name did not pass" }
}

tool xvlog ../rtl/requantizer.v ../rtl/fxp_mac.v ../rtl/mac_baseline.v ../rtl/fir_filter.v ../tb/tb_fxp_mac.v ../tb/tb_fir_filter.v

foreach {cfg w f acc} {1 8 7 20  2 16 15 36} {
    foreach {r s mode} {1 1 ""  0 1 _trunc  1 0 _wrap  0 0 _trunc_wrap} {
        set p [list CFG $cfg DATA_W $w FRAC_W $f ACC_W $acc ROUND_EN $r SAT_EN $s]
        simulate tb_fxp_mac mac tb_fxp_mac_C$cfg$mode $p [expr {$mode eq ""}]
    }
    set p [list CFG $cfg DATA_W $w FRAC_W $f ACC_W $acc BASELINE 1]
    simulate tb_fxp_mac base tb_mac_baseline_C$cfg $p 0
    set p [list CFG $cfg DATA_W $w FRAC_W $f ACC_W $acc REQ_PIPE 1]
    simulate tb_fxp_mac pipe tb_fxp_mac_C${cfg}_pipe $p 0
    foreach {r mode} {1 ""  0 _trunc} {
        set p [list CFG $cfg DATA_W $w FRAC_W $f ROUND_EN $r]
        simulate tb_fir_filter fir tb_fir_C$cfg$mode $p [expr {$mode eq ""}]
    }
}
cd $root
