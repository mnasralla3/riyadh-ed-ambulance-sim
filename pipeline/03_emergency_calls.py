import os, numpy as np, pandas as pd
W=os.environ['PROJECT_DIR']; S=W+'/.cache/sim'
TT=pd.read_csv(W+'/results/data/freeflow_minutes_edge_to_ed.csv.gz',index_col=0)
EW=pd.read_csv(W+'/results/data/edge_population_weights.csv').set_index('edge')
E=pd.read_csv(W+'/results/data/riyadh_ed_candidates.csv').set_index('ed_name')
ED7=['Al Iman General Hospital','King Salman Hospital','King Saud Medical City','King Fahad Medical City',
     'Prince Mohammed bin Abdulaziz Hospital','Al Yamama Hospital','King Fahad Hospital (National Guard, KAMC)']
code={n:k for n,k in zip(ED7,['IMAN','KSAL','KSMC','KFMC','PMBA','YAMA','KAMC'])}
pd.Series(code).to_csv(W+'/results/data/ed_codes.csv',header=['code'])
def make_calls(seed,rate_h=30,t0=900,t1=4500):
    rng=np.random.default_rng(1000+seed)
    n=rng.poisson(rate_h*(t1-t0)/3600); t=np.sort(rng.uniform(t0,t1,n))
    p=EW['pop']/EW['pop'].sum(); edges=rng.choice(EW.index.values,size=n,p=p.values)
    rows=[]
    for i,(ti,e) in enumerate(zip(t,edges)):
        near=TT.loc[e,ED7].nsmallest(3)
        rows.append(dict(call=f's{seed}c{i}',t=round(ti,1),edge=e,eds='|'.join(code[x] for x in near.index),
                         ed_edges='|'.join(E.loc[x,'edge'] for x in near.index),ff_min='|'.join(f'{v:.2f}' for v in near.values)))
    return pd.DataFrame(rows)
for s in (1,2,3):
    C=make_calls(s); C.to_csv(f'{S}/calls_s{s}.csv',index=False); print(s,len(C))
print(C.head(3).to_string())