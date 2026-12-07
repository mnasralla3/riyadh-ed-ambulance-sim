import subprocess, sumo, time, os, pandas as pd
SH=sumo.SUMO_HOME; W=os.environ['PROJECT_DIR']; S=W+'/.cache/sim'; os.makedirs(S,exist_ok=True)
EW=pd.read_csv(W+'/results/data/edge_population_weights.csv')
def wfile(path):
    with open(path,'w') as f:
        f.write('<meandata>\n <interval begin="0" end="86400" id="pop">\n')
        for e,v in zip(EW.edge,EW['pop']): f.write(f'  <edge id="{e}" value="{v:.3f}"/>\n')
        f.write(' </interval>\n</meandata>\n')
wfile(S+'/pop.src.xml'); wfile(S+'/pop.dst.xml')
net=W+'/results/network/riyadh.net.xml.gz'
def make_trips(vph,seed,tag,dur=3600):
    period=3600/vph
    cmd=['python',SH+'/tools/randomTrips.py','-n',net,'-o',f'{S}/{tag}.trips.xml','-b','0','-e',str(dur),'-p',f'{period:.5f}',
         '--weights-prefix',S+'/pop','--seed',str(seed),'--min-distance','1500','--validate','--fringe-factor','1',
         '--trip-attributes','departLane="best" departSpeed="max"']
    r=subprocess.run(cmd,capture_output=True,text=True); return r
t=time.time(); r=make_trips(20000,1,'pilot20k'); print('trips rc',r.returncode,round(time.time()-t,1),'s',r.stderr[-300:])
import xml.etree.ElementTree as ET
print('trips',sum(1 for _ in ET.parse(f'{S}/pilot20k.trips.xml').getroot().iter('trip')))