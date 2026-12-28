# Standalone R90 elastic analyses. kN, m, s.
# [REF docs/source/components/model/portable_linear.py.md, docs/validation/NET20_TANGENT.md]
proc cd95 {t state dynamic} {
    if {$t <= 0 || $t > 6} {error "NBC spectrum period outside (0,6]"}
    set shape [expr {$dynamic && $t < 0.1 ? 1+15*$t : min(2.5,2.5/$t,10./($t*$t))}]
    return [expr {0.35*$shape*($state eq "uls" ? 1./4.9 : 0.2/1.2)}]
}
proc sum95 {values} {
    set total 0.
    foreach v $values {set total [expr {$total+$v}]}
    return $total
}
proc forces95 {t state} {
    global weights elevations
    set k [expr {min(2.,max(1.,0.75+0.5*$t))}]
    set terms {}
    foreach w $weights z $elevations {lappend terms [expr {$w*pow($z,$k)}]}
    set c [expr {[cd95 $t $state 0]*[sum95 $weights]/[sum95 $terms]}]
    set f {}
    foreach v $terms {lappend f [expr {$v*$c}]}
    return $f
}
proc read95 {} {
    global masters
    set u {}
    foreach n $masters {lappend u [nodeDisp $n 1] [nodeDisp $n 2] [nodeDisp $n 6]}
    return $u
}
proc check95 {expected} {
    global supports
    reactions
    set sums {0. 0. 0.}
    set values {}
    foreach n $supports {
        set r [nodeReaction $n]
        lappend values {*}$r
        for {set j 0} {$j<3} {incr j} {lset sums $j [expr {[lindex $sums $j]+[lindex $r $j]}]}
    }
    foreach a $sums b $expected {if {abs($a+$b)>0.05} {error "Equilibrium $sums vs $expected"}}
    return $values
}
proc system95 {second step} {
    constraints Transformation
    numberer RCM
    system UmfPack
    if {$second} {
        if {$step == 0.2} {test NormDispIncr 1.e-8 50} else {test NormUnbalance 0.001 30}
        algorithm ModifiedNewton -factoronce
    } else {algorithm Linear}
    integrator LoadControl $step
    analysis Static
}
proc gravity95 {state} {
    global structures loads fullWeight preloadWeight
    [dict get $structures $state]
    [dict get $loads $state]
    system95 1 0.2
    if {[analyze 5] != 0} {error "Gravity failed"}
    set expected [expr {$state eq "gravity" ? $fullWeight : $preloadWeight}]
    set reactions [check95 [list 0 0 [expr {-$expected}]]]
    loadConst -time 0
    puts "Gravity $state $expected kN balanced"
    return $reactions
}
proc solve95 {axis ecc f d l second} {
    global widths masters loads fullWeight liveWeight pending
    foreach tag $pending {
        remove loadPattern $tag
        remove timeSeries $tag
    }
    set pending {}
    reset
    wipeAnalysis
    if {$d || $l} {
        [dict get $loads gravity] $d $l
        set pending {700001 700002 700003 700004 700005}
    }
    set e [expr {(2*$axis-1)*$ecc*.05*[lindex $widths $axis]}]
    set v [sum95 $f]
    if {[llength $f]} {
        timeSeries Linear 990001
        pattern Plain 990001 990001 {
            foreach node $masters force $f {
                load $node [expr {(1-$axis)*$force}] [expr {$axis*$force}] 0. 0. 0. [expr {$e*$force}]
            }
        }
        lappend pending 990001
    }
    system95 $second 1.
    if {[analyze 1] != 0} {error "P-Delta or ESM convergence failure"}
    set expected [list [expr {(1-$axis)*$v}] [expr {$axis*$v}] [expr {-$d*($fullWeight-$liveWeight)-$l*$liveWeight}]]
    set ::lastReactions [check95 $expected]
    return [read95]
}
proc edges95 {u axis} {
    global widths elevations
    set previous 0.
    set twist 0.
    set height 0.
    set drifts {}
    set lever [expr {.5*[lindex $widths $axis]}]
    set j 0
    foreach z $elevations {
        set a [lindex $u [expr {$j+$axis}]]
        set b [lindex $u [expr {$j+2}]]
        foreach sign {-1 1} {lappend drifts [expr {($a-$previous+$sign*$lever*($b-$twist))/($z-$height)}]}
        set height $z
        set previous $a
        set twist $b
        incr j 3
    }
    return $drifts
}
proc esm95 {state out} {
    global structures pending weights elevations areas schedule strengthGravity
    [dict get $structures $state] 1
    set pending {}
    set ref {}
    foreach axis {0 1} {
        set te [expr {0.075*pow([lindex $elevations end],.75)/sqrt([lindex $areas $axis])}]
        set fi [forces95 $te $state]
        set u [solve95 $axis 0 $fi 0 0 0]
        set top 0.
        set bot 0.
        set i $axis
        foreach w $weights f $fi {
            set x [lindex $u $i]
            set top [expr {$top+$w*$x*$x}]
            set bot [expr {$bot+9.81*$f*$x}]
            incr i 3
        }
        set tr [expr {2*acos(-1)*sqrt($top/$bot)}]
        set t [expr {min($tr,1.25*$te)}]
        set basis($axis) [forces95 $t $state]
        lappend ref [sum95 $basis($axis)]
        puts "ESM $state [lindex {X Y} $axis] T=$t V=[lindex $ref end]"
        foreach e {-1 1} {set first($axis,$e) [edges95 [solve95 $axis $e $basis($axis) 0 0 0] $axis]}
    }
    [dict get $structures $state]
    set pending {}
    if {$state eq "uls"} {
        solve95 0 0 {} {*}$strengthGravity 1
        save95 $out/ULS_gravity_supports.csv $::lastReactions
    }
    set stream [open $out/${state}_static.csv w]
    puts $stream "case,storey,axis,D,L,E,ecc,Fi_kN,V_kN,ux_m,uy_m,rz_rad,first,pdelta,ratio,design_drift"
    foreach row [dict get $schedule $state] {
        lassign $row name direction factor e d l
        set axis [expr {$direction eq "Y"}]
        if {![info exists bare($d,$l)]} {set bare($d,$l) [solve95 0 0 {} $d $l 1]}
        set f {}
        foreach value $basis($axis) {lappend f [expr {$value*$factor}]}
        set u {}
        foreach a [solve95 $axis $e $f $d $l 1] b $bare($d,$l) {lappend u [expr {$a-$b}]}
        save95 $out/${name}_supports.csv $::lastReactions
        set drift [edges95 $u $axis]
        set shear [sum95 $f]
        set i 0
        foreach force $f {
            set j [expr {2*$i}]
            set a [expr {abs($factor)*max(abs([lindex $first($axis,$e) $j]),abs([lindex $first($axis,$e) $j+1]))}]
            set b [expr {max(abs([lindex $drift $j]),abs([lindex $drift $j+1]))}]
            set design ""
            if {![string match IS_* $name]} {set design [expr {.85*($state eq "uls" ? 3.5 : 1.)*$b}]}
            set k [expr {3*$i}]
            puts $stream [join [list $name [incr i] $direction $d $l $factor $e $force $shear {*}[lrange $u $k $k+2] $a $b [expr {$a ? $b/$a : ""}] $design] ,]
            set shear [expr {$shear-$force}]
        }
        puts "Completed $name"
    }
    close $stream
    return $ref
}
proc save95 {file values} {
    global supports
    set f [open $file w]
    set i 0
    foreach n $supports {
        puts $f "$n,[join [lrange $values $i $i+5] ,]"
        incr i 6
    }
    close $f
}

# Equal 5% damping. Each list is a signed modal response, BEFORE combination.
proc cqc95 {values} {
    global rho95
    set q 0.
    set norm 0.
    foreach a $values row $rho95 {
        set s 0.
        foreach b $values r $row {set s [expr {$s+$b*$r}]}
        set q [expr {$q+$a*$s}]
        set norm [expr {$norm+$a*$a}]
    }
    if {abs($q)==Inf || $q < -1.e-9*max(1.,$norm)} {error "Invalid CQC"}
    return [expr {sqrt(max(0.,$q))}]
}
# Gravity-tangent recovery, see docs/validation/NET20_TANGENT.md.
# Only generated, offset-free PDelta elasticBeamColumn elements participate.
# Use the element's transformation argument, never its tag or category.
proc preload95 {state} {
    global structures loads supports
    set definition [info body [dict get $structures $state]]
    set loading [info body [dict get $loads $state]]
    if {[regexp {(^|\n)\s*eleLoad\s} "$definition\n$loading"]} {
        error "Direct element loads require separate tangent recovery"
    }
    set transforms {}
    set frames {}
    foreach original [split $definition "\n"] {
        set line [string trim $original]
        if {[string first "geomTransf " $line]==0 && [string first "PDelta" $line]>=0} {
            if {![regexp {^geomTransf (?:\[expr .*"PDelta".*\]|PDelta) ([0-9]+) \S+ \S+ \S+$} $line -> tag]} {
                error "Unsupported PDelta transformation or offset: $line"
            }
            dict set transforms $tag 1
        } elseif {[string first "element elasticBeamColumn " $line]==0} {
            set transform [lindex $line 11]
            if {![dict exists $transforms $transform]} {continue}
            lassign $line cmd type tag i j
            lassign [nodeCoord $i] xi yi zi
            lassign [nodeCoord $j] xj yj zj
            set a [expr {$xj-$xi}]
            set b [expr {$yj-$yi}]
            set c [expr {$zj-$zi}]
            set length [expr {sqrt($a*$a+$b*$b+$c*$c)}]
            if {$length<=0} {error "Invalid frame length $tag"}
            set x [expr {$a/$length}]
            set y [expr {$b/$length}]
            set z [expr {$c/$length}]
            set f [eleForce $tag]
            if {[llength $f]!=12} {error "Unexpected frame channels $tag"}
            set n [expr {$x*[lindex $f 6]+$y*[lindex $f 7]+$z*[lindex $f 8]}]
            dict set frames $tag [list $i $j $x $y $z $length $n \
                [expr {$i in $supports}] [expr {$j in $supports}]]
        }
    }
    return $frames
}
proc tangent95 {frame f target} {
    upvar 1 $target add
    lassign $frame i j x y z length preload si sj
    lassign [nodeDisp $i] xi yi zi
    lassign [nodeDisp $j] xj yj zj
    set a [expr {$xi-$xj}]
    set b [expr {$yi-$yj}]
    set c [expr {$zi-$zj}]
    set axial [expr {$a*$x+$b*$y+$c*$z}]
    set current [expr {$x*[lindex $f 6]+$y*[lindex $f 7]+$z*[lindex $f 8]}]
    set gain [expr {($preload-$current)/$length}]
    foreach k {0 1 2} l {6 7 8} u [list $a $b $c] dir [list $x $y $z] {
        set d [expr {$gain*($u-$axial*$dir)}]
        lset f $k [expr {[lindex $f $k]+$d}]
        lset f $l [expr {[lindex $f $l]-$d}]
        if {$si} {
            if {![info exists add($i,$k)]} {set add($i,$k) 0.}
            set add($i,$k) [expr {$add($i,$k)+$d}]
        }
        if {$sj} {
            if {![info exists add($j,$k)]} {set add($j,$k) 0.}
            set add($j,$k) [expr {$add($j,$k)-$d}]
        }
    }
    return $f
}
proc spectrum95 {state out ref} {
    global masters supports elevations widths rho95 driftLimit
    set gravity [gravity95 $state]
    # Keep the committed preload. A fresh linear analysis avoids carrying
    # the gravity algorithm into the eigensolve. The R90 cluster straddles
    # mode 40. Converge through the gap at 67, then truncate BEFORE any
    # participation, missing mass, response spectrum or CQC calculations.
    wipeAnalysis
    system95 0 1.
    set start [clock milliseconds]
    set solved [eigen -genBandArpack 67]
    if {[llength $solved]!=67} {error "Expected all 67 ARPACK eigenvalues"}
    set last 0.
    foreach value $solved {
        if {!($value>0. && $value<Inf && $value>=$last)} {error "Invalid ARPACK spectrum"}
        set last $value
    }
    set lam [lrange $solved 0 39]
    puts "ARPACK $state solved 67, retaining 40 in [expr {([clock milliseconds]-$start)/1000.}] s"
    if {[llength $lam]!=40 || [lindex $lam 0]<=0 || sqrt([lindex $lam end])>=66*acos(-1)} {
        error "Check eigenvalues and NBC 7.3 missing mass"
    }
    set props [modalProperties -return]
    foreach a {X Y} {
        set coverage($a) [lindex [dict get $props partiMassRatiosCumuM$a] 39]
        if {!($coverage($a)>=90 && $coverage($a)<=100.001)} {error "Modal mass $a"}
    }
    set rho95 {}
    foreach a $lam {
        set row {}
        foreach b $lam {
            set x [expr {sqrt($b/$a)}]
            lappend row [expr {.02*(1+$x)*pow($x,1.5)/(pow(1-$x*$x,2)+.01*$x*(1+$x)*(1+$x))}]
        }
        lappend rho95 $row
    }
    set zeros [lrepeat [llength $masters] 0.]
    set fm $zeros
    set nodes {}
    foreach n [getNodeTags] {
        set m [nodeMass $n 3]
        if {$m<=0.} {continue}
        set h [nodeCoord $n 3]
        set i 0
        while {$h>[lindex $elevations $i]+1.e-7} {incr i}
        if {$h>1.e-7} {lset fm $i [expr {[lindex $fm $i]+$m}]} else {set i -1}
        lappend nodes [list $n $m $i]
    }
    set frames [preload95 $state]
    responseSpectrumAnalysis 1 -Tn 0. 6. -Sa 0. 0. -mode 1
    # Capture both reaction and element baselines at zero spectral acceleration.
    reactions
    set zeroReactions {}
    foreach n $supports {lappend zeroReactions {*}[nodeReaction $n]}
    set tags [getEleTags]
    set index [open $out/${state}_elements.csv w]
    puts $index "element,components"
    set base {}
    foreach tag $tags {
        set b [eleForce $tag]
        puts $index "$tag,[llength $b]"
        lappend base {*}$b
    }
    close $index
    set bin [open $out/${state}_global_modes.bin wb]
    set modes [open $out/${state}_modes.csv w]
    puts $modes "T_s,GammaX,GammaY,massX_pct,massY_pct"
    set j -1
    foreach lambda $lam {
        set mode [expr {[incr j]+1}]
        set t [expr {2*acos(-1)/sqrt($lambda)}]
        set sa [expr {9.81*[cd95 $t $state 1]}]
        set part 0.
        set k 0
        foreach key {MX MY MZ RMX RMY RMZ} {
            incr k
            set p [lindex [dict get $props partiFactor$key] $j]
            if {abs($p)>abs($part)} {set part $p;set dof $k}
        }
        if {abs($part)<1.e-20} {error "No participation in mode $mode"}
        set line [list $t]
        foreach key {partiFactorMX partiFactorMY partiMassRatiosMX partiMassRatiosMY} {
            lappend line [lindex [dict get $props $key] $j]
        }
        puts $modes [join $line ,]
        set gm 0.
        set torque 0.
        set levels(X) $zeros
        set levels(Y) $zeros
        foreach node $nodes {
            lassign $node n m i
            lassign [nodeEigenvector $n $mode] x y z
            set gm [expr {$gm+$m*($x*$x+$y*$y+$z*$z)}]
            if {$i>=0} {
                lset levels(X) $i [expr {[lindex $levels(X) $i]+$m*$x}]
                lset levels(Y) $i [expr {[lindex $levels(Y) $i]+$m*$y}]
            }
        }
        foreach n $masters m $fm {set torque [expr {$torque+$m*[nodeEigenvector $n $mode 6]}]}
        set val [expr {$sa/abs($part)}]
        responseSpectrumAnalysis $dof -Tn 0. 6. -Sa $val $val -mode $mode
        set sign [expr {$part<0 ? -1 : 1}]
        array unset add
        set forces {}
        set k -1
        foreach tag $tags {
            set row [eleForce $tag]
            if {[dict exists $frames $tag]} {
                set row [tangent95 [dict get $frames $tag] $row add]
            }
            foreach v $row {lappend forces [expr {$sign*($v-[lindex $base [incr k]])}]}
        }
        puts -nonewline $bin [binary format d* $forces]
        reactions
        set reactions {}
        set k -1
        foreach n $supports {
            set direction 0
            foreach v [nodeReaction $n] {
                if {[info exists add($n,$direction)]} {set v [expr {$v+$add($n,$direction)}]}
                lappend reactions [expr {$sign*($v-[lindex $zeroReactions [incr k]])}]
                incr direction
            }
        }
        set u [read95]
        foreach a {X Y} axis {0 1} width $widths {
            set p [lindex [dict get $props partiFactorM$a] $j]
            # Sum signed supports in this mode. CQC of absolute values at
            # separate nodes would not preserve the base resultant.
            set signed 0.
            for {set m $axis} {$m<[llength $reactions]} {incr m 6} {
                set signed [expr {$signed+[lindex $reactions $m]}]
            }
            set drift [edges95 $u $axis]
            foreach label {E0 Eplus Eminus} ecc {0 1 -1} {
                set key ${a}_$label
                set g [expr {$p+$ecc*.05*$width*$torque/$gm}]
                lappend gamma($key) $g
                lappend shear($key) [expr {$gm*$sa*$p*$g}]
                lappend reactionBase($key) [expr {$signed*$g}]
                set s 0.
                set i [llength $masters]
                foreach f [lreverse $levels($a)] {
                    incr i -1
                    set s [expr {$s+$f*$sa*$g}]
                    lappend story($key,$i) $s
                    lappend disp($key,$i) [expr {$g*$sign*[lindex $u [expr {3*$i+$axis}]]}]
                }
                set i -1
                foreach v $drift {lappend edge($key,[incr i]) [expr {$g*$sign*$v}]}
                set i -1
                foreach v $reactions {lappend support($key,[incr i]) [expr {$g*$v}]}
            }
        }
    }
    close $bin
    close $modes
    set summary [open $out/${state}_mrsm.csv w]
    set balance [open $out/${state}_base_balance.csv w]
    puts $balance "axis_case,inertia_kN,support_kN,absolute_error_kN,relative_error,status"
    puts $summary "axis_case,raw_kN,scale,scaled_kN,drift,mass_pct,displacement_factor,limit,drift_ok"
    set amp [expr {$state eq "uls" ? 3.5 : 1.}]
    set limit [dict get $driftLimit $state]
    foreach a {X Y} target $ref {
        foreach label {E0 Eplus Eminus} {
            set key ${a}_$label
            set raw [cqc95 $shear($key)]
            if {$raw<=0 || $target<=0} {error "Nonpositive shear"}
            set scale [expr {max(1.,$target/$raw)}]
            set recovered [cqc95 $reactionBase($key)]
            set gap [expr {abs($recovered-$raw)/$raw}]
            set status [expr {$gap<=1.e-4 ? "MATCH" : "OPEN"}]
            puts $balance "$key,[expr {$scale*$raw}],[expr {$scale*$recovered}],[expr {$scale*abs($recovered-$raw)}],$gap,$status"
            if {$status eq "OPEN"} {puts stderr "MRSM support balance OPEN: $state $key $gap"}
            set scales($key) $scale
            set prefix $out/${state}_$key
            set f [open ${prefix}_gamma.csv w]
            puts $f [join $gamma($key) ,]
            close $f
            set f [open ${prefix}_stories.csv w]
            puts $f "z_m,scaled_V_kN,design_disp_m,drift_edge1,drift_edge2"
            set i 0
            set j 0
            set peak 0.
            foreach z $elevations {
                set v [expr {$scale*[cqc95 $story($key,$i)]}]
                set d [expr {$amp*[cqc95 $disp($key,$i)]}]
                set b [expr {$amp*[cqc95 $edge($key,$j)]}]
                incr j
                set c [expr {$amp*[cqc95 $edge($key,$j)]}]
                incr j
                set peak [expr {max($peak,$b,$c)}]
                puts $f "$z,$v,$d,$b,$c"
                incr i
            }
            close $f
            set values {}
            for {set k 0} {$k<6*[llength $supports]} {incr k} {
                lappend values [expr {$scale*[cqc95 $support($key,$k)]}]
            }
            save95 ${prefix}_supports.csv $values
            puts $summary "$key,$raw,$scale,[expr {$raw*$scale}],$peak,$coverage($a),1,$limit,[expr {$peak<=$limit}]"
            puts "MRSM $state $key raw $raw scale $scale drift $peak"
        }
    }
    close $summary
    close $balance
    end95 $out $state [llength $base]
}
# Compile a symmetric CQC expression once per case. The coefficients come
# exclusively from the computed modal properties and the case force scale.
proc end95 {out state count} {
    global rho95
    upvar 1 gamma gamma scales scales
    set keys [array names gamma]
    set m [llength $rho95]
    set names {}
    for {set j 0} {$j<$m} {incr j} {lappend names v$j}
    foreach key $keys {
        set terms {}
        for {set i 0} {$i<$m} {incr i} {
            set row {}
            for {set j $i} {$j<$m} {incr j} {
                set a [expr {[lindex $rho95 $i $j]*[lindex $gamma($key) $i]*[lindex $gamma($key) $j]*($i==$j ? 1. : 2.)}]
                if {abs($a)==Inf} {error "Non-finite CQC coefficient"}
                lappend row [format {(%s)*$v%d} $a $j]
            }
            lappend terms [format {$v%d*(%s)} $i [join $row +]]
        }
        set body [format {lassign $column %s
            set q [expr {%s}]
            if {abs($q)==Inf || $q < -1.e-9} {error "Invalid element CQC"}
            return [expr {%s*sqrt(max(0.,$q))}]} [join $names] [join $terms +] $scales($key)]
        proc calc95_$key {column} $body
        set dest($key) [open $out/${state}_${key}_scaled_elements.bin wb]
    }
    set src [open $out/${state}_global_modes.bin rb]
    for {set start 0} {$start<$count} {incr start 1024} {
        set n [expr {min(1024,$count-$start)}]
        for {set i 0} {$i<$m} {incr i} {
            seek $src [expr {8*($i*$count+$start)}]
            binary scan [read $src [expr {8*$n}]] d* row
            if {[llength $row]!=$n} {error "Truncated element recorder"}
            set j 0
            foreach v $row {lappend col($j) $v;incr j}
        }
        foreach key $keys {
            set block {}
            for {set j 0} {$j<$n} {incr j} {lappend block [calc95_$key $col($j)]}
            puts -nonewline $dest($key) [binary format d* $block]
        }
        unset col
    }
    close $src
    foreach key $keys {close $dest($key)}
}
proc run95 {stage} {
    if {$stage ni {gravity uls sls all}} {error "Use --run gravity|uls|sls|all"}
    set out [file join [file dirname [info script]] [file rootname [file tail [info script]]]_tcl_[clock microseconds]]
    if {[file exists $out]} {error "Existing results"}
    file mkdir $out
    puts $out
    if {$stage in {gravity all}} {save95 $out/gravity_supports.csv [gravity95 gravity]}
    foreach state {uls sls} {
        if {$stage ne "all" && $stage ne $state} {continue}
        set ref [esm95 $state $out]
        spectrum95 $state $out $ref
    }
    set f [open $out/complete.txt w]
    puts $f $stage
    close $f
}
