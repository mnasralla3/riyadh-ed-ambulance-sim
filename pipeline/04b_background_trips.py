import subprocess, sumo, os, time, numpy as np, pandas as pd
from concurrent.futures import ThreadPoolExecutor
SH=sumo.SUMO_HOME; W=os.environ['PROJECT_DIR']; S=W+'/.cache/sim'; net=W+'/results/network/riyadh.net.xml.gz'
def make(vph,seed,tag):
    return subprocess.run(['python',SH+'/tools/randomTrips.py','-n',net,'-o',f'{S}/{tag}.trips.xml','-b','0','-e','3600','-p',f'{3600/vph:.6f}',
     '--weights-prefix',S+'/pop','--seed',str(seed),'--min-distance','1500','--fringe-factor','1','--trip-attributes','departLane="best" departSpeed="max"'],capture_output=True,text=True).returncode
jobs=[(50000,21,'peak_s1'),(50000,22,'peak_s2'),(15000,31,'off_s1'),(15000,32,'off_s2')]
t=time.time()
with ThreadPoolExecutor(2) as ex: print(list(ex.map(lambda j: make(*j),jobs)),round(time.time()-t),'s')
# calls: 40 per hour between 900 and 3000 s; three nearest EDs by free-flow time
TT=pd.read_csv(W+'/results/data/freeflow_minutes_edge_to_ed.csv.gz',index_col=0)
EW=pd.read_csv(W+'/results/data/edge_population_weights.csv').set_index('edge')
E=pd.read_csv(W+'/results/data/riyadh_ed_candidates.csv').set_index('ed_name')
code=pd.read_csv(W+'/results/data/ed_codes.csv',index_col=0)['code']; ED7=list(code.index)
for tag,seed in [('peak_s1',1),('peak_s2',2),('off_s1',3),('off_s2',4)]:
    rng=np.random.default_rng(500+seed); n=rng.poisson(40*2100/3600); tt=np.sort(rng.uniform(900,3000,n))
    p=EW['pop']/EW['pop'].sum(); edges=rng.choice(EW.index.values,size=n,p=p.values); rows=[]
    for i,(ti,e) in enumerate(zip(tt,edges)):
        near=TT.loc[e,ED7].nsmallest(3)
        rows.append(dict(call=f'{tag}_c{i}',t=round(ti,1),edge=e,eds='|'.join(code[x] for x in near.index),
                         ed_edges='|'.join(E.loc[x,'edge'] for x in near.index),ff_min='|'.join(f'{v:.3f}' for v in near.values)))
    pd.DataFrame(rows).to_csv(f'{S}/calls_{tag}.csv',index=False); print(tag,n)