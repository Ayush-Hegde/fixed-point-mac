set root [file normalize [file join [file dirname [info script]] ..]]
file mkdir $root/results/diagrams
set dcp [lindex [glob $root/build_impl*/mac_C2.dcp] end]
open_checkpoint $dcp
start_gui
show_schematic [concat [get_cells -hierarchical] [get_ports]]
write_schematic -force -format pdf -orientation landscape $root/results/diagrams/mac_C2_schematic.pdf
stop_gui
exit
