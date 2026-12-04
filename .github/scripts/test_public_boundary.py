#!/usr/bin/env python3
"""Offline boundary regression: synthetic logs only, no credentials/network/TTS."""
import base64,gzip,hashlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));import safe_logs
from failure_diagnostics import classify,public_line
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
 # Exercise the exact stage-7 failure path with a synthetic traceback and secret.
 for name in ['check_sources.py','check_dictation_runtime.py','check_voice_intent.py','check_physics_sources.py']:
  (scripts/name).write_text('pass\n')
 for name in ['check_ai_network.sh','check_physics.sh']:(scripts/name).write_text('exit 0\n')
 stage7_lines=['import sys','print('+repr('Traceback (most recent call last):')+')','print('+repr('  File "/private/'+SECRET+'/scripts/check_tts_ui_native.py", line 130, in fixture')+')','print('+repr('AssertionError: '+SECRET+' https://private.invalid/?key='+SECRET)+')','sys.exit(1)']
 (scripts/'check_tts_unified.py').write_text('\n'.join(stage7_lines)+'\n')
 r=subprocess.run([sys.executable,str(HERE/'private_build.py'),'build'],env=env,capture_output=True,text=True)
 assert r.returncode!=0 and 'stage=private-stage-7 code=1' in r.stderr and 'component=chat-ui-fixture line=130 kind=assertion' in r.stderr and SECRET not in r.stdout+r.stderr and 'https://' not in r.stdout+r.stderr and '/private/' not in r.stdout+r.stderr;checks+=1
 env['SOURCE_SHA']='main; '+SECRET
 r=subprocess.run([sys.executable,str(HERE/'private_build.py'),'preflight'],env=env,capture_output=True,text=True);assert r.returncode!=0 and SECRET not in r.stdout+r.stderr;checks+=1
 # Native-failure diagnostics emit only fixed enums and bounded line numbers.
 diag=pathlib.Path(d)/'synthetic-private.log'
 cases=[
  ('Traceback (most recent call last):\\n  File "/private/'+SECRET+'/scripts/check_tts_ui_native.py", line 130, in <module>\\nAssertionError: '+SECRET+' https://host/?key='+SECRET,('chat-ui-fixture',130,'assertion')),
  ('/tmp/private/scripts/tts_unified_fixture.m:47:2: error: '+SECRET,('tts-unified-objc-fixture',47,'compile-error')),
  ('Traceback (most recent call last):\\n  File "/private/scripts/check_tts_unified.py", line 101001, in run\\nRuntimeError: '+SECRET,('unknown',0,'uncaught-exception')),
  ('/private/'+SECRET+'/fake_source.py:44: error: '+SECRET,('unknown',0,'compile-error')),
  ('ordinary warning '+SECRET,('unknown',0,'unknown'))]
 for content,expected in cases:
  diag.write_text(content);result=classify(diag);line=public_line(result)
  assert result==expected and SECRET not in line and 'https://' not in line and '/private/' not in line and str(expected[1]) in line;checks+=1
 diag.write_text('Undefined symbols for architecture arm64\\n'+SECRET)
 assert classify(diag)==('unknown',0,'link-error') and SECRET not in public_line(classify(diag));checks+=1
 diag.write_text('')
 assert classify(diag,-9)==('unknown',0,'signal');checks+=1
 # Prefer native compiler/runtime source line over check_tts_unified.py:9 wrapper.
 diag.write_text('\n'.join(['+ '+SECRET+' C compile',SECRET+' fixture policy check ok','+ '+SECRET+' unified run','Traceback (most recent call last):','  File "/tmp/'+SECRET+'/scripts/check_tts_unified.py", line 9, in run','subprocess.CalledProcessError: '+SECRET,'Assertion failed: (('+SECRET+'), function DFYFixture, file scripts/tts_unified_fixture.m, line 132.)']))
 assert classify(diag)==('tts-unified-objc-fixture',132,'assertion')
 line=public_line(classify(diag));assert all(x not in line for x in [SECRET,'function','file','scripts/','Assertion','\\n']);checks+=1
 # C assert carries arbitrary expression/path/function; expose only component and line.
 diag.write_text('\n'.join(['+ '+SECRET+' C run','policy: scripts/tts_policy_fixture.c:32: main: Assertion `'+SECRET+' && key="'+SECRET+'` failed.']))
 result=classify(diag);line=public_line(result)
 assert result==('tts-policy-c-fixture',32,'assertion') and SECRET not in line and 'key=' not in line and '/scripts/' not in line;checks+=1
 # Earlier expected negative checks cannot override final failing subprocess kind.
 diag.write_text('\n'.join(['+ '+SECRET+' UI run',SECRET+' expected assertion failure (negative test)','+ '+SECRET+' unified compile','scripts/DFYAIVolcTTS.m:77:4: error: '+SECRET]))
 assert classify(diag)==('volc-tts-production',77,'compile-error');checks+=1
 print('PASS public boundary offline cases='+str(checks)+': exact markers/evidence preserved; diagnostic/prefix injection, truncation, duplicate/tampered evidence, source mismatch and subprocess failure rejected; native Apple/C assertions prefer inner source locations; fixed-enum diagnostics resist pseudo-secrets; no network')
