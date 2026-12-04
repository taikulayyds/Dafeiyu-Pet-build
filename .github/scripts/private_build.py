#!/usr/bin/env python3
"""Trusted public orchestration; all private subprocess diagnostics stay mode 0600."""
import base64,json,os,pathlib,re,subprocess,sys,urllib.request,urllib.parse,urllib.error
from safe_logs import validated_output
from failure_diagnostics import classify,public_line
HERE=pathlib.Path(__file__).resolve().parent
ROOT=pathlib.Path(os.environ.get('RUNNER_TEMP','/tmp'))/'dfy-private-source'
LOG=pathlib.Path(os.environ.get('RUNNER_TEMP','/tmp'))/'dfy-private-diagnostics.log'
REPO='https://api.github.com/repos/taikulayyds/Dafeiyu-Pet/'
LAST_RETURN_CODE=None
def require(ok):
 if not ok:raise ValueError('guard rejected')
def inputs():
 s=os.environ.get('SOURCE_SHA','');t=os.environ.get('RELEASE_TAG','');v=os.environ.get('VARIANT','')
 require(re.fullmatch('[0-9a-f]{40}',s) is not None)
 require(re.fullmatch('test-[a-z0-9][a-z0-9._-]{0,79}',t) is not None)
 require(v in ('rootless','roothide'));return s,t,v
def api(path,body=None):
 q=urllib.request.Request(REPO+path,data=body,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
 with urllib.request.urlopen(q,timeout=60) as r:return json.load(r)
def release(s,t):
 r=api('releases/tags/'+t);require(r['prerelease'] is True and r['draft'] is False and r['target_commitish']==s)
 obj=api('git/ref/tags/'+t)['object']
 for _ in range(4):
  if obj['type']=='commit':break
  require(obj['type']=='tag');obj=api('git/tags/'+obj['sha'])['object']
 require(obj['type']=='commit' and obj['sha']==s)
 try:latest=api('releases/latest');require(latest['id']!=r['id'])
 except urllib.error.HTTPError as error:
  require(error.code==404)
 return r
def private_run(args,env=None,cwd=ROOT):
 global LAST_RETURN_CODE
 fd=os.open(LOG,os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
 with os.fdopen(fd,'ab') as f:
  p=subprocess.run(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT)
 LAST_RETURN_CODE=p.returncode
 require(p.returncode==0)
def main():
 mode=sys.argv[1];stage=mode
 try:
  s,t,v=inputs()
  if mode=='preflight':
   r=release(s,t);require(not r['assets'])
  elif mode=='fetch':
   require(not ROOT.exists());ROOT.mkdir(mode=0o700)
   e=os.environ.copy();e.update(GIT_CONFIG_COUNT='1',GIT_CONFIG_KEY_0='http.https://github.com/.extraheader',GIT_CONFIG_VALUE_0='AUTHORIZATION: basic '+base64.b64encode(('x-access-token:'+os.environ['GH_TOKEN']).encode()).decode())
   private_run(['git','init','-q'],e);private_run(['git','remote','add','origin','https://github.com/taikulayyds/Dafeiyu-Pet.git'],e)
   # Full history is required by native fixtures which reference immutable old Git objects.
   private_run(['git','fetch','--quiet','origin'],e);private_run(['git','checkout','--quiet','--detach',s],e)
   require(subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==s)
  elif mode=='build':
   # Do not expose repository tokens to private build subprocesses.
   e={k:val for k,val in os.environ.items() if not any(x in k.upper() for x in ('TOKEN','SECRET','PASSWORD','API_KEY','GIT_CONFIG'))}
   steps=[['python3','scripts/check_sources.py'],['python3','scripts/check_dictation_runtime.py'],['python3','scripts/check_voice_intent.py'],['bash','scripts/check_ai_network.sh'],['sh','scripts/check_physics.sh'],['python3','scripts/check_physics_sources.py'],['python3','scripts/check_tts_unified.py','--require-native'],['python3','scripts/check_tts_ui_native.py'],['sh','build.sh',v]]
   for n,args in enumerate(steps):
    stage='private-stage-'+str(n+1);LAST_RETURN_CODE=None;private_run(args,e)
   stage='evidence-boundary';markers=json.loads((HERE/'public_markers.json').read_text())
   safe=validated_output(LOG,ROOT,v,s,os.environ['GITHUB_RUN_ID'],os.environ['GITHUB_RUN_ATTEMPT'],markers)
   sys.stdout.write(safe)
  elif mode=='publish':
   r=release(s,t);ps=list((ROOT/'packages').glob('*.deb'));require(len(ps)==1);p=ps[0]
   require(re.fullmatch(r'com\.minis\.dafeiyupet_[0-9A-Za-z.+~-]+_iphoneos-arm64e?\.deb',p.name) is not None)
   require(p.is_file() and not p.is_symlink() and p.stat().st_size<=512*1024*1024)
   arch=subprocess.check_output(['dpkg-deb','-f',str(p),'Architecture'],stderr=subprocess.DEVNULL,text=True).strip()
   require(arch==('iphoneos-arm64' if v=='rootless' else 'iphoneos-arm64e'))
   require(all(a['name']!=p.name for a in r['assets']))
   url=r['upload_url'].split('{')[0];require(url=='https://uploads.github.com/repos/taikulayyds/Dafeiyu-Pet/releases/'+str(r['id'])+'/assets')
   data=p.read_bytes();q=urllib.request.Request(url+'?name='+urllib.parse.quote(p.name,safe=''),data=data,method='POST',headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Content-Type':'application/vnd.debian.binary-package'})
   with urllib.request.urlopen(q,timeout=180) as f:asset=json.load(f)
   require(asset['name']==p.name and asset['size']==len(data))
  else:raise ValueError('unknown mode')
 except Exception:
  # Never format exception bodies, command output, source paths or server responses.
  print('DFY_BUILDER_FAILED stage='+stage+' code=1',file=sys.stderr)
  if mode=='build' and stage=='private-stage-9':
   from build_diagnostics import diagnostic
   print(diagnostic(LOG),file=sys.stderr)
  if mode=='build' and stage=='private-stage-7':
   print(public_line(classify(LOG,LAST_RETURN_CODE)),file=sys.stderr)
  return 1
 print('DFY_BUILDER_OK stage='+mode);return 0
if __name__=='__main__':sys.exit(main())
