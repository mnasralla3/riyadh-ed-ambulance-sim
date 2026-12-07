import subprocess, os, time
from concurrent.futures import ThreadPoolExecutor
W=os.environ['PROJECT_DIR']; S=W+'/.cache/sim'
jobs=[]
for tag,end,seed in [('peak_s1',4800,'21'),('peak_s2',4800,'22'),('off_s1',4200,'31'),('off_s2',4200,'32')]:
    for prio in (0,1):
        jobs.append((tag,end,seed,prio))
def run(j):
    tag,end,seed,prio=j; t=time.time()
    r=subprocess.run(['python',W+'/results/code/run_probe.py',f'{S}/{tag}.trips.xml',f'{S}/calls_{tag}.csv',f'{S}/{tag}_p{prio}',seed,str(prio),str(end)],capture_output=True,text=True)
    msg=f"{tag} p{prio} rc={r.returncode} {round(time.time()-t)}s {r.stdout.strip()[-80:]} {r.stderr.strip()[-200:]}"
    open(f'{S}/batch.log','a').write(msg+'\n'); return msg
t0=time.time()
with ThreadPoolExecutor(2) as ex:
    for m in ex.map(run,jobs): print(m)
print('total',round(time.time()-t0),'s')