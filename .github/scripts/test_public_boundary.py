#!/usr/bin/env python3
"""Offline boundary regression: synthetic logs only, no credentials/network/TTS."""
import base64,gzip,hashlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));import safe_logs
SECRET='SYNTHETIC_SECRET_NEVER_PUBLIC';S='a'*40
markers=json.loads((HERE/'public_markers.json').read_text())
def digest(b):return hashlib.sha256(b).hexdigest()
with tempfile.TemporaryDirectory() as d:
 root=pathlib.Path(d)/'dfy-private-source';root.mkdir();(root/'packages').mkdir();p=root/'packages/com.minis.dafeiyupet_1.7.1+customtts5_iphoneos-arm64.deb';p.write_bytes(b'synthetic DEB boundary test, not a valid package')
 files={}
 for name in safe_logs.FILES:
  path=root/name;path.parent.mkdir(parents=True,exist_ok=True);b=b'public resource fixture';path.write_bytes(b);files[name]={'bytes':len(b),'sha256':digest(b),'text':b.decode()}
 e={'schema':1,'sourceSHA':S,'scheme':'rootless','runID':'123','runAttempt':'1','emissionPoint':'after-build.sh-final-native-package-gates','files':files,'packages':[{'name':p.name,'bytes':p.stat().st_size,'sha256':digest(p.read_bytes())}]}
 def block(obj):
  z=gzip.compress(json.dumps(obj,sort_keys=True,separators=(',', ':'),ensure_ascii=False).encode(),mtime=0);h=digest(z);b64=base64.b64encode(z).decode();return ['DFY_DELIVERY_EVIDENCE_BEGIN v1 rootless '+h+' '+str(len(z))]+['DFY_EVIDENCE_DATA '+b64[i:i+160] for i in range(0,len(b64),160)]+['DFY_DELIVERY_EVIDENCE_END v1 rootless '+h]
 log=pathlib.Path(d)/'raw.log';env=os.environ.copy()
 def run(lines):
  log.write_text('\n'.join(lines)+'\n');return subprocess.run([sys.executable,str(HERE/'safe_logs.py'),str(log),str(root),'rootless',S,'123','1'],capture_output=True,text=True)
 noise=[SECRET,'PASS '+SECRET,'private.m:47: warning: '+SECRET,'::error::'+SECRET,markers[0]+' '+SECRET]
 lines=['2026-12-04T00:00:00.0000000Z '+m for m in markers]+noise+block(e)
 r=run(lines);assert r.returncode==0 and SECRET not in r.stdout+r.stderr
 assert all(m in r.stdout for m in markers) and '\n'.join(block(e)) in r.stdout
 checks=1
 for bad in [noise+block(e),lines+block(e),lines[:-1],lines+['DFY_EVIDENCE_DATA '+SECRET]]:
  r=run(bad);assert r.returncode!=0 and SECRET not in r.stdout+r.stderr and 'DFY_EVIDENCE_DATA' not in r.stdout;checks+=1
 for key,value in [('sourceSHA','b'*40),('runID','999'),('scheme','roothide'),('extra',SECRET)]:
  bad=json.loads(json.dumps(e));bad[key]=value;r=run(markers+noise+block(bad));assert r.returncode!=0 and SECRET not in r.stdout+r.stderr;checks+=1
 bad=json.loads(json.dumps(e));n=next(iter(files));bad['files'][n]['text']=SECRET;r=run(markers+block(bad));assert r.returncode!=0 and SECRET not in r.stdout+r.stderr;checks+=1
 # Exercise orchestration failure: warning/error remains in mode-0600 local log, no stdout leak.
 scripts=root/'scripts';scripts.mkdir(exist_ok=True);(scripts/'check_sources.py').write_text('import sys\nprint('+repr(SECRET)+')\nsys.exit(7)\n')
 env.update(RUNNER_TEMP=d,SOURCE_SHA=S,RELEASE_TAG='test-boundary',VARIANT='rootless',GITHUB_RUN_ID='123',GITHUB_RUN_ATTEMPT='1')
 r=subprocess.run([sys.executable,str(HERE/'private_build.py'),'build'],env=env,capture_output=True,text=True)
 assert r.returncode!=0 and SECRET not in r.stdout+r.stderr
 raw=pathlib.Path(d)/'dfy-private-diagnostics.log';assert SECRET in raw.read_text() and raw.stat().st_mode&0o777==0o600;checks+=1
 env['SOURCE_SHA']='main; '+SECRET
 r=subprocess.run([sys.executable,str(HERE/'private_build.py'),'preflight'],env=env,capture_output=True,text=True);assert r.returncode!=0 and SECRET not in r.stdout+r.stderr;checks+=1
 print('PASS public boundary offline cases='+str(checks)+': exact markers/evidence preserved; diagnostic/prefix injection, truncation, duplicate/tampered evidence, source mismatch and subprocess failure rejected; no network')
