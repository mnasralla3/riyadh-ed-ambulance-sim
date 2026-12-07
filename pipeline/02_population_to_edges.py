import os, numpy as np, pandas as pd, sumolib, time
W=os.environ['PROJECT_DIR']
net=sumolib.net.readNet(W+'/results/network/riyadh.net.xml.gz')
P=pd.read_csv(W+'/.cache/worldpop_riyadh_100m.csv.gz')
# aggregate 100 m cells into ~500 m zones
P['zi']=((P.lat-24.56)/0.0045).astype(int); P['zj']=((P.lon-46.52)/0.0050).astype(int)
Z=P.groupby(['zi','zj']).apply(lambda g:pd.Series(dict(pop=g['pop'].sum(),lat=np.average(g.lat,weights=g['pop']),lon=np.average(g.lon,weights=g['pop'])))).reset_index()
Z=Z[Z['pop']>=1]; print('zones',len(Z),'pop',round(Z['pop'].sum()))
# candidate edges: drivable, not motorway/links (people access via local roads)
cand=[e for e in net.getEdges() if e.allows('passenger') and not e.getType().startswith('highway.motorway')]
mid=np.array([np.mean(e.getShape(),axis=0) for e in cand])
from scipy.spatial import cKDTree
T=cKDTree(mid)
xy=np.array([net.convertLonLat2XY(lo,la) for la,lo in zip(Z.lat,Z.lon)])
d,idx=T.query(xy,k=3)
Z['snap_m']=d[:,0]
# keep zones within 1.5 km of a modelled road (others are served by streets outside the arterial network)
keep=Z.snap_m<=1500; print('zones kept',keep.sum(),'pop kept',round(Z.loc[keep,'pop'].sum()),f"({100*Z.loc[keep,'pop'].sum()/Z['pop'].sum():.1f}%)")
w={}
for (dd,ii),p,k in zip(zip(d,idx),Z['pop'],keep):
    if not k: continue
    for j in ii: w[cand[j].getID()]=w.get(cand[j].getID(),0)+p/3
EW=pd.Series(w,name='pop').rename_axis('edge').reset_index()
EW.to_csv(W+'/results/data/edge_population_weights.csv',index=False)
print('edges with population weight',len(EW),'median snap m',round(Z.loc[keep,'snap_m'].median()))