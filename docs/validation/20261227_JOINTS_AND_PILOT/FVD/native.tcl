wipe
model basic -ndm 2 -ndf 3
node 1 0 0
node 2 1 0
fix 1 1 1 1
fix 2 0 1 1
mass 2 100.0 0 0
uniaxialMaterial ViscousDamper 1 362478.46104403114 5200.0 0.4 0
element twoNodeLink 1 1 2 -mat 1 -dir 1
timeSeries Trig 1 0 4.5 1.5
pattern Plain 1 1 {load 2 3200.0 0 0}
constraints Plain
numberer Plain
system BandGeneral
test NormDispIncr 1e-12 40
algorithm Newton
integrator Newmark 0.5 0.25
analysis Transient
set f [open native.csv w]
puts $f "time_s,link_m,velocity_m_s,force_kN"
puts $f "0,0,0,0"
for {set i 0} {$i<1800} {incr i} {
 if {[analyze 1 0.0025] != 0} {close $f;exit 3}
 puts $f [join [list [getTime] [nodeDisp 2 1] [nodeVel 2 1] [lindex [eleResponse 1 basicForce] 0]] ,]
}
close $f
wipe
exit 0
