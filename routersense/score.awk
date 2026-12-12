# Consume features.awk output. Margin scores are not calibrated probabilities.
BEGIN {
    if ((getline line < model)!=1 || split(line,a," ")!=8 || a[1]!="RS1") {
        print "Invalid or missing model" > "/dev/stderr";exit 2
    }
    close(model)
    for (j=2;j<=8;j++) if(a[j] !~ /^-?[0-9]+([.][0-9]+)?$/ || a[j]>80 || a[j]< -80) {
        print "Invalid coefficient" > "/dev/stderr";exit 2
    }
}
$2!="OK" || NF!=10 {print $1,"UNKNOWN","-",$3,$4;next}
{
    if (lo!="" && ($10<lo-8 || $10>hi+8)) {print $1,"UNKNOWN","-",$3,"level_shift"; next}
    z=a[2]+0
    for(j=1;j<=6;j++) z+=a[j+2]*$(j+3)
    score=(z>40?1:(z< -40?0:1/(1+exp(-z))))
    state=(score>=.60?"MOTION_LIKE":(score<=.40?"QUIET_LIKE":"UNKNOWN"))
    printf "%d %s %.6f %d %s\n",$1,state,score,$3,(state=="UNKNOWN"?"ambiguous":"ok")
}
