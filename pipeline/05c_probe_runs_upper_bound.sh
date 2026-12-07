cd $PROJECT_DIR/.cache/sim
export PROBE_NET=$PROJECT_DIR/results/network/riyadh_osmsignals.net.xml.gz
P=$PROJECT_DIR/results/code/run_probe.py
for t in off_s1 peak_s1; do
  END=4500
  ( python $P $t.trips.xml calls_$t.csv osmsig_${t}_p0 1 0 $END > osmsig_${t}_p0.log 2>&1 ) &
  ( python $P $t.trips.xml calls_$t.csv osmsig_${t}_p1 1 1 $END > osmsig_${t}_p1.log 2>&1 ) &
  wait
  echo "$t done"; tail -1 osmsig_${t}_p0.log osmsig_${t}_p1.log
done