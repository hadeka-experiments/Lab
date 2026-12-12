# Strict parsers for local Linux radio status. Never print SSIDs or keys.
mode=="info" {
    if($1=="wiphy") phy=$2
    if($1=="addr") addr=tolower($2)
    if($1=="type") kind=$2
    if($1=="channel" && $3 ~ /^\([0-9]+$/) freq=substr($3,2)
}
mode=="station" {
    if($1=="rx" && $2=="packets:" && $3 ~ /^[0-9]+$/) rx=$3
    if($1=="signal:" && $2 ~ /^-[0-9]+$/) signal=$2
    if($1=="inactive" && $2=="time:" && $3 ~ /^[0-9]+$/) inactive=$3
}
mode=="self" && $1 ~ /^[0-9]+\.[0-9]+$/ {
    for(i=2;i<=NF;i++) {
        if($i=="Beacon") break
        if($i ~ /^-[0-9]+dBm$/ && $(i+1)=="signal") {
            val=$i; sub(/dBm$/,"",val)
            if(!got) { origin=$1;got=1 }
            d=($1-origin)*1000
            if(d>=0 && d<4000) printf "%.3f %d\n",d,val
            break
        }
    }
}
END {
    if (mode=="info") {
        if(phy !~ /^[0-9]+$/ || freq !~ /^[0-9]+$/ || addr=="" || kind=="") exit 1
        print kind,phy,freq,addr
    }
    if(mode=="station"){
        if(rx=="" || signal=="" || (inactive!="" && inactive>200)) exit 1
        print rx,signal
    }
}
