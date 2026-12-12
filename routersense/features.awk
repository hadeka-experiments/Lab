# Input: one recording, elapsed ms and RSSI dBm, separated by space or comma.
# Output: one line per four-second window. 0-based window, status, n, then
# six features and the mean dBm for drift checks. No interpolation.
BEGIN { FS="[ ,\t]+"; win=0; reset() }
function reset(   i) {
    n=0; bad=""; first=-1; prev=-1; lastbin=-1
    for (i in hist) delete hist[i]
}
function absval(v) {return v<0?-v:v}
function qtile(q,   j,c) {
    for (j=-115;j<=-5;j++) {
        c+=hist[j]
        if (c>=q*n) return j
    }
    return -5
}
function emit(   i,j,s,s2,d,d5,jumps,b,b2,k,total,sd,u,v,m) {
    if (bad=="") {
        if (n<27) bad="sparse"
        else if (first>500 || prev<3500) bad="short"
    }
    if (bad!="") {print win,"UNKNOWN",n,bad; return}
    for (i=1;i<=n;i++) {
        s+=x[i]; s2+=x[i]*x[i]
        if (i>1) {
            u=absval(x[i]-x[i-1]); d+=u
            if (u>=2) jumps++
        }
        if (i>5) d5+=absval(x[i]-x[i-5])
        if (i>=6) {
            b=0; b2=0
            for(j=i-5;j<=i;j++) {b+=x[j];b2+=x[j]*x[j]}
            v=b2/6-(b/6)^2; total+=sqrt(v>0?v:0)
        }
    }
    m=s/n; v=s2/n-m*m; sd=sqrt(v>0?v:0)
    printf "%d OK %d %.8f %.8f %.8f %.8f %.8f %.8f %.4f\n",win,n,log(1+sd),log(1+d/(n-1)),log(1+d5/(n-5)),log(1+qtile(.90)-qtile(.10)),jumps/(n-1),log(1+total/(n-5)),m
}
/^[ \t]*#/ || /^[ \t]*$/ {next}
{
    if (NF!=2 || $1 !~ /^[0-9]+([.][0-9]+)?$/ || $2 !~ /^-?[0-9]+([.][0-9]+)?$/) {bad="format";next}
    t=$1+0; r=$2+0
    if (t>86400000 || (seen && t<=last)) {bad="time"; next}
    seen=1;last=t
    w=int(t/4000)
    if (w>win+1000) {bad="gap";next}
    while (win<w) {emit(); reset(); win++}
    if (r> -5 || r< -115) {bad="range";next}
    t-=4000*win; bin=int(t/100)
    if (bin==lastbin) next
    if (n==0) first=t
    if (n>0 && t-prev>500) bad="gap"
    prev=t; lastbin=bin; x[++n]=int(r-0.5); hist[x[n]]++
}
END {emit()}
