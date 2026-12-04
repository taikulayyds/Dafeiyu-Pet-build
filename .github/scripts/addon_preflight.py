#!/usr/bin/env python3
"""Public-only Simulator diagnostics. Never print subprocess output or paths."""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile
from addon_channel import build_environment
PROFILE='(version 1) (allow default) (deny network*)'

def classify(data):
    try: obj=json.loads(data)
    except (ValueError,UnicodeError): return ('invalid-json',-1,-1)
    if not isinstance(obj,dict) or not isinstance(obj.get('runtimes'),list): return ('invalid-schema',-1,-1)
    rows=obj['runtimes']
    if any(not isinstance(x,dict) for x in rows): return ('invalid-schema',-1,-1)
    return ('valid',len(rows),sum(x.get('isAvailable') is True and '.iOS-' in str(x.get('identifier','')) for x in rows))

def probe(label,env,root,sandbox=False,merged=False,device_set='missing'):
    cmd=['/usr/bin/xcrun','simctl']
    if device_set!='default':
        if device_set=='existing': (root/'devices').mkdir(mode=0o700)
        cmd+=['--set',str(root/'devices')]
    cmd+=['list','runtimes','--json']
    if sandbox: cmd=['/usr/bin/sandbox-exec','-p',PROFILE]+cmd
    try:
        r=subprocess.run(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT if merged else subprocess.PIPE,timeout=90)
        state,n,ios=classify(r.stdout)
        err=r.stderr or b''
        flags=[]
        for name,pattern in [('permission',rb'(?i)permission|not permitted|denied'),('service',rb'(?i)CoreSimulatorService|connection.*invalid|connection.*refused'),('warning',rb'(?i)warning'),('device-set',rb'(?i)device set|deviceset'),('usage',rb'(?i)usage:|unrecognized|unknown option'),('toolchain',rb'(?i)unable to find|active developer|invalid developer'),('runtime',rb'(?i)runtime')]:
            if re.search(pattern,err): flags.append(name)
        print('PREFLIGHT '+json.dumps({'case':label,'exit':r.returncode,'json':state,'runtimes':n,'ios_available':ios,'stderr_nonempty':bool(err),'stderr_categories':flags},sort_keys=True),flush=True)
    except subprocess.TimeoutExpired: print('PREFLIGHT '+json.dumps({'case':label,'exit':-999,'json':'timeout'}),flush=True)
    except Exception: print('PREFLIGHT '+json.dumps({'case':label,'exit':-998,'json':'launch-error'}),flush=True)

def main():
    print('PREFLIGHT scope=public-only secrets=none source-fetch=none',flush=True)
    root=pathlib.Path(tempfile.mkdtemp(prefix='addon-preflight-',dir=os.environ['RUNNER_TEMP']))
    try:
        env=build_environment(root)
        for tool,cmd in [('macos',['/usr/bin/sw_vers','-productVersion']),('xcode',['/usr/bin/xcodebuild','-version'])]:
            r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
            m=re.search(rb'(\d{1,3}(?:\.\d{1,3}){0,3})',r.stdout)
            print('PREFLIGHT version='+tool+' value='+(m.group(1).decode() if m else 'unknown'),flush=True)
        for label,e,s,d in [('host-default',dict(os.environ),False,'default'),('host-existing',dict(os.environ),False,'existing'),('host-missing',dict(os.environ),False,'missing'),('allowlisted-existing',env,False,'existing'),('sandbox-existing',env,True,'existing')]:
            p=root/label;p.mkdir(mode=0o700);probe(label,e,p,s,False,d)
    finally: shutil.rmtree(root,ignore_errors=True)
if __name__=='__main__': main()
