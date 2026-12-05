#!/usr/bin/env python3
"""No secret/source; bounded same-sandbox runtime and public SDK diagnostics."""
import json,os,pathlib,platform,re,shutil,subprocess,sys,tempfile
from addon_channel import build_environment
from sdk_compile import describe
PROFILE='(version 1) (allow default) (deny network*)'
FRAMEWORK='System/Library/PrivateFrameworks/Preferences.framework'
def execute(command,merged=False,timeout=90):
 try:
  r=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT if merged else subprocess.PIPE,timeout=timeout)
  return r.returncode,r.stdout,r.stderr or b''
 except subprocess.TimeoutExpired:return -999,b'',b''
 except Exception:return -998,b'',b''
def runtime(root,merged):
 devices=root/('merged' if merged else 'separate');devices.mkdir()
 rc,out,err=execute(['xcrun','simctl','--set',str(devices),'list','runtimes','--json'],merged)
 row={'case':'merged' if merged else 'separate','exit':rc,'json':'unparsed','stderr_nonempty':bool(err)};ios=[]
 try:
  obj=json.loads(out)
  if type(obj) is not dict or type(obj.get('runtimes')) is not list or any(type(r) is not dict for r in obj['runtimes']):row['json']='schema'
  else:
   row['json']='valid';ios=[r for r in obj['runtimes'] if r.get('isAvailable') is True and '.iOS-' in str(r.get('identifier',''))];row['ios_available']=len(ios)
 except (ValueError,UnicodeError):row['json']='invalid'
 data=out+err
 row['warning']=bool(re.search(rb'(?i)warning',data));row['service']=bool(re.search(rb'(?i)CoreSimulatorService|connection.*invalid|connection.*refused',data));row['permission']=bool(re.search(rb'(?i)permission|not permitted|denied',data))
 # Fixed category only; confirms a complete JSON payload follows a warning prefix.
 row['json_after_prefix']=False
 if row['json']=='invalid' and b'{' in out:
  try:
   suffix=json.loads(out[out.index(b'{'):]);row['json_after_prefix']=type(suffix) is dict and type(suffix.get('runtimes')) is list
  except (ValueError,UnicodeError):pass
 print('RECOVERY_RUNTIME '+json.dumps(row,sort_keys=True),flush=True)
 return ios

def child(root):
 runtime(root,True);ios=runtime(root,False)
 rc,out,_=execute(['xcrun','--sdk','iphonesimulator','--show-sdk-path'])
 if rc:print('RECOVERY_SDK sdk-unavailable',flush=True);return
 sdk=pathlib.Path(out.decode().strip());framework=None
 candidates=[sdk/FRAMEWORK]
 if ios:
  r=max(ios,key=lambda x:tuple(map(int,x['version'].split('.'))))
  if r.get('runtimeRoot'):candidates.append(pathlib.Path(r['runtimeRoot'])/FRAMEWORK)
  if r.get('bundlePath'):candidates.append(pathlib.Path(r['bundlePath'])/'Contents/Resources/RuntimeRoot'/FRAMEWORK)
 framework=next((p for p in candidates if any((p/n).is_file() for n in ('Preferences.tbd','Preferences'))),None)
 source=root/'public.m';source.write_text('#import <UIKit/UIKit.h>\n#import <Foundation/Foundation.h>\nint main(void) { @autoreleasepool { return 0; } }\n')
 command=['xcrun','--sdk','iphonesimulator','clang','-target',platform.machine()+'-apple-ios16.0-simulator','-isysroot',str(sdk)]
 if framework:command+=['-F',str(framework.parent)]
 command+=['-fobjc-arc','-fblocks',str(source),'-framework','UIKit','-framework','Foundation','-framework','CoreFoundation']
 if framework:command+=['-framework','Preferences']
 command+=['-o',str(root/'public')]
 from recovery_sdk import details,missing_subframework
 def compile_case(label,cmd):
  rc,out,err=execute(cmd,timeout=120);text=(out+err).decode(errors='replace')
  row={'case':label,'exit':rc,'preferences_interface':framework is not None,'sdk':describe(text.splitlines()),'details':details(text)}
  print('RECOVERY_SDK '+json.dumps(row,sort_keys=True),flush=True)
  return rc,text
 rc,text=compile_case('baseline',command)
 public=list(command)
 if framework:
  i=public.index('-F');del public[i:i+2]
  i=public.index('Preferences');del public[i-1:i+1]
 prc,_=compile_case('public-headers-link',public)
 if rc and prc==0 and framework:
  linkonly=list(command);i=linkonly.index('-F');linkonly[i:i+2]=['-Xlinker','-F','-Xlinker',str(framework.parent)]
  compile_case('linker-only-private-search',linkonly)
 sub=missing_subframework(text,sdk)
 if rc and sub:
  withsub=list(command);withsub[4:4]=['-F',str(sub)]
  compile_case('confirmed-subframework-search',withsub)

def main():
 if len(sys.argv)==3 and sys.argv[1]=='child':child(pathlib.Path(sys.argv[2]));return
 root=pathlib.Path(tempfile.mkdtemp(prefix='addon-recovery-',dir=os.environ['RUNNER_TEMP']))
 try:
  env=build_environment(root);work=root/'probe';work.mkdir()
  r=subprocess.run(['/usr/bin/sandbox-exec','-p',PROFILE,sys.executable,__file__,'child',str(work)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=420)
  # Child's only outputs are fixed prefixes followed by bounded JSON generated here.
  for line in r.stdout.decode(errors='strict').splitlines():
   if len(line)<=1024 and line.startswith(('RECOVERY_RUNTIME {','RECOVERY_SDK {','RECOVERY_SDK sdk-unavailable')):print(line,flush=True)
  print('RECOVERY_PREFLIGHT exit='+str(r.returncode),flush=True)
 finally:shutil.rmtree(root,ignore_errors=True)
if __name__=='__main__':main()
