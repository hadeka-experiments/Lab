# Class-balanced L2 logistic regression. Input label (0/1), six features.
# The reference model is fit from scratch. Local training can use a prior.
function die(s) {print "Training refused: " s > "/dev/stderr"; invalid=1; exit 2}
BEGIN {
    if (prior!="") {
        if ((getline line < prior)!=1 || split(line,a," ")!=8 || a[1]!="RS1") die("bad prior")
        close(prior)
        for(j=0;j<=6;j++) w[j]=p[j]=a[2+j]+0
    }
    if (lambda=="") lambda=.012
}
{
    if (NF!=7 || $1 !~ /^[01]$/) die("invalid label or feature count")
    y[++n]=$1; count[$1]++
    for (j=1;j<=6;j++) {
        if ($(j+1) !~ /^[0-9]+([.][0-9]+)?$/ || $(j+1)>6) die("invalid feature")
        f[n,j]=$(j+1)+0
    }
}
END {
    if (invalid) exit 2
    if (count[0]<8 || count[1]<8) die("need at least 8 usable windows per class")
    for(iter=1;iter<=400;iter++) {
        for(j=0;j<=6;j++) g[j]=0
        for(i=1;i<=n;i++) {
            z=w[0]; for(j=1;j<=6;j++) z+=w[j]*f[i,j]
            e=(1/(1+exp(-z))-y[i])/(2*count[y[i]])
            g[0]+=e
            for(j=1;j<=6;j++) g[j]+=e*f[i,j]
        }
        w[0]-=.40*g[0]
        for(j=1;j<=6;j++) w[j]-=.40*(g[j]+lambda*(w[j]-p[j]))
    }
    printf "RS1"
    for(j=0;j<=6;j++) printf " %.10f",w[j]
    print ""
}
