import os, numpy as np, pandas as pd, sumolib, networkx as nx
W=os.environ['PROJECT_DIR']
net=sumolib.net.readNet(W+'/results/network/riyadh.net.xml.gz')
G=nx.DiGraph()
for e in net.getEdges():
    if not e.allows('passenger'): continue
    tt=e.getLength()/max(e.getSpeed(),1.0)
    for c in e.getOutgoing():
        if c.allows('passenger'): G.add_edge(e.getID(),c.getID(),w=tt)
tt_edge={e.getID():e.getLength()/max(e.getSpeed(),1.0) for e in net.getEdges()}
E=pd.read_csv(W+'/results/data/riyadh_ed_candidates.csv'); EW=pd.read_csv(W+'/results/data/edge_population_weights.csv')
T={}
for name,edge in zip(E.ed_name,E.edge):
    d=nx.single_source_dijkstra_path_length(G.reverse(copy=False),edge,weight='w')   # time from any edge to ED edge
    T[name]=pd.Series(d)
TT=pd.DataFrame(T).reindex(EW.edge)/60.0   # minutes, free flow
TT.index.name='edge'; TT.to_csv(W+'/results/data/freeflow_minutes_edge_to_ed.csv.gz')
EW=EW.set_index('edge')
near=TT.idxmin(axis=1); mint=TT.min(axis=1)
cat=EW['pop'].groupby(near).sum().sort_values(ascending=False)
print('free-flow minutes to nearest ED: median',round(mint.median(),1),'p90',round(mint.quantile(.9),1),'| unreachable edges',int(TT.isna().all(axis=1).sum()))
print((cat/1e3).round(0).rename('catchment pop (thousands), nearest by free-flow time'))
mo=['Al Iman General Hospital','King Salman Hospital','King Saud Medical City','King Fahad Medical City','Prince Mohammed bin Abdulaziz Hospital','Al Yamama Hospital','King Fahad Hospital (National Guard, KAMC)']
near7=TT[mo].idxmin(axis=1); cat7=EW['pop'].groupby(near7).sum()
print((cat7/1e3).round(0).rename('catchment pop (thousands), MOH EDs + KAMC only'))
cat7.rename('pop').to_csv(W+'/results/data/catchment_pop_moh_kamc.csv')