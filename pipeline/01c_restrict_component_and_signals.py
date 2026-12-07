import subprocess, sumo
SH=sumo.SUMO_HOME; C=W+'/.cache'; nc=SH+'/bin/netconvert'
open(C+'/keep_edges.txt','w').write('\n'.join(sorted(scc)))
out=W+'/results/network/riyadh.net.xml.gz'
cmd=[nc,'-s',out,'--keep-edges.input-file',C+'/keep_edges.txt',
 '--tls.guess','--tls.guess.threshold','69','--tls.join','--tls.default-type','actuated','--tls.discard-simple',
 '--ignore-errors','--no-warnings','-o',out]
# threshold: sum of incoming speeds (m/s) above which an unsignalised junction is guessed as signalised; 69 m/s ~ e.g. 4 approaches at ~62 km/h (assumption)
r=subprocess.run(cmd,capture_output=True,text=True); print(r.returncode, r.stderr[-400:])
net=sumolib.net.readNet(out)
edges=[e for e in net.getEdges() if e.allows('passenger')]
print('edges',len(edges),'km',round(sum(e.getLength() for e in edges)/1000),'TLS',len(net.getTrafficLights()))
G=nx.DiGraph([(e.getID(),c.getID()) for e in edges for c in e.getOutgoing()])
print('SCC share',round(100*len(max(nx.strongly_connected_components(G),key=len))/G.number_of_nodes(),1))