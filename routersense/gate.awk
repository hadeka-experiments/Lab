# Each row: actual label, window index, predicted state, score, n, reason
# Inconclusive and missing predictions both count against the pass threshold.
{
    if(NF!=6 || $1 !~ /^[01]$/ || $3 !~ /^(UNKNOWN|MOTION_LIKE|QUIET_LIKE)$/) err=1
    total[$1]++
    if($3=="UNKNOWN") abstain++
    if(($1==1 && $3=="MOTION_LIKE") || ($1==0 && $3=="QUIET_LIKE")) good[$1]++
}
END {
    printf "Held-out checks: quiet %d/%d, walking %d/%d, unknown %d\n",good[0],total[0],good[1],total[1],abstain
    if(err || total[0]<12 || total[1]<12 || good[0]/total[0]<0.80 || good[1]/total[1]<0.80) exit 1
}
