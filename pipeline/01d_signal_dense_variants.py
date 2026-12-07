import subprocess, sumo, os, sumolib
SH=sumo.SUMO_HOME; W=os.environ['PROJECT_DIR']; N=W+'/results/network'
for thr in (40,30):
    out=f'{N}/riyadh_dense{thr}.net.xml.gz'
    r=subprocess.run([SH+'/bin/netconvert','-s',f'{N}/riyadh.net.xml.gz','--tls.guess','--tls.guess.threshold',str(thr),'--tls.join','--tls.default-type','actuated',
                      '--tls.discard-simple','--ignore-errors','--no-warnings','-o',out],capture_output=True,text=True)
    n=sumolib.net.readNet(out); base=sumolib.net.readNet(f'{N}/riyadh.net.xml.gz') if thr==40 else base
    same=set(e.getID() for e in n.getEdges())==set(e.getID() for e in base.getEdges())
    tlsnodes=sum(1 for x in n.getNodes() if x.getType().startswith('traffic_light'))
    print(thr,'rc',r.returncode,'TLS programmes',len(n.getTrafficLights()),'signalised nodes',tlsnodes,'same edges',same)
print('base TLS',len(base.getTrafficLights()),sum(1 for x in base.getNodes() if x.getType().startswith('traffic_light')))