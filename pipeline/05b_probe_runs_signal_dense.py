import subprocess, os, time
from concurrent.futures import ThreadPoolExecutor
W=os.environ['PROJECT_DIR']; S=W+'/.cache/sim'
while sum(1 for l in open(f'{S}/batch.log') if ' rc=' in l)<8: time.sleep(20)
env=dict(os.environ,PROBE_NET=W+'/results/network/riyadh_dense30.net.xml.gz')
def run(prio):
    t=time.time()
    r=subprocess.run(['python',W+'/results/code/run_probe.py',f'{S}/peak_s1.trips.xml',f'{S}/calls_peak_s1.csv',f'{S}/dense_s1_p{prio}','21',str(prio),'4800'],capture_output=True,text=True,env=env)
    m=f"dense_s1 p{prio} rc={r.returncode} {round(time.time()-t)}s {r.stdout.strip()[-60:]} {r.stderr.strip()[-200:]}"
    open(f'{S}/batch.log','a').write(m+'\n'); return m
with ThreadPoolExecutor(2) as ex:
    for m in ex.map(run,(0,1)): print(m)