import os, subprocess, sumo, time
W=os.environ['PROJECT_DIR']; C=W+'/.cache'; os.makedirs(W+'/results/network',exist_ok=True)
SUMO_HOME=sumo.SUMO_HOME; os.environ['SUMO_HOME']=SUMO_HOME
nc=os.path.join(SUMO_HOME,'bin','netconvert'); print(SUMO_HOME, os.path.exists(nc))
out=W+'/results/network/riyadh.net.xml.gz'
cmd=[nc,'--osm-files',f'{C}/riyadh_export.osm,{C}/riyadh_export_east.osm',
 '--type-files',os.path.join(SUMO_HOME,'data','typemap','osmNetconvert.typ.xml'),
 '--geometry.remove','--roundabouts.guess','--ramps.guess','--junctions.join','--junctions.corner-detail','5',
 '--tls.guess-signals','--tls.discard-simple','--tls.join','--tls.default-type','actuated',
 '--edges.join','--keep-edges.by-vclass','passenger','--remove-edges.isolated','--keep-edges.components','1',
 '--output.street-names','--output.original-names','--osm.all-attributes','false',
 '--ignore-errors','--no-warnings','--log',C+'/netconvert.log','-o',out]
t=time.time(); r=subprocess.run(cmd,capture_output=True,text=True); print('rc',r.returncode,round(time.time()-t,1),'s'); print(r.stderr[-1500:])
print(open(C+'/netconvert.log').read()[-1500:])