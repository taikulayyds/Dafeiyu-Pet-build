#!/usr/bin/env python3
"""Public Coopanion orchestration. No private text is ever a public diagnostic."""
import base64, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tarfile, tempfile, urllib.request, urllib.error
ROOT = pathlib.Path(__file__).resolve().parents[2]
LOCKPATH = ROOT / '.github/scripts/coopanion-lock.json'
REPO = 'taikulayyds/Dafeiyu-Pet'
BRANCH = 'refs/heads/test/coopanion-apple-1611'
UPSTREAM = '22d7960084ee2c8a7303aeb92eae98c31e799d63'
RESOURCE = 'project/layout/Library/Application Support/PetDFYCoopanion/Resources'
H40 = re.compile(r'^[0-9a-f]{40}$')
H64 = re.compile(r'^[0-9a-f]{64}$')
class Gate(Exception): pass
def require(x):
    if not x: raise Gate()
def canonical(p):
    require(isinstance(p, str) and 0 < len(p) < 512 and not p.startswith('/') and '\\' not in p)
    require(all(x not in ('', '.', '..') for x in p.split('/')) and not any(ord(c)<32 for c in p))
    return p
def sha(b): return hashlib.sha256(b).hexdigest()
def oid(b): return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def encoded(x): return json.dumps(x, sort_keys=True, separators=(',',':')).encode()
def lock_read():
    b=LOCKPATH.read_bytes(); require(len(b)<2000000); d=json.loads(b)
    require(d['schema']==1 and d['source_repo']==REPO and d['source_root']=='CoopanionSource')
    require(H40.fullmatch(d['source_sha']) and H64.fullmatch(d['nonce']))
    require(d['upstream_commit']==UPSTREAM and d['status']=='SEALED')
    require(0<len(d['files'])<100 and len(d['upstream'])==2082)
    for records in (d['files'],d['upstream']):
        seen=set()
        for r in records:
            canonical(r['path']); require(r['path'] not in seen); seen.add(r['path'])
            require(H40.fullmatch(r['oid']) and H64.fullmatch(r['sha256']) and 0<=r['size']<=8388608)
    require(sum(x['size'] for x in d['files'])<16000000)
    require(sum(x['size'] for x in d['upstream'])<268435456)
    require(d['files_sha256']=='3551bb37fd589723efe80edf378031d8dead35e4781461d66e358ffb79794126')
    require(d['catalog_sha256']=='5a46ef394927ff3434fa17c002c5fe913631b2858c022265835834715d391bd9')
    return d

def work():
    p=pathlib.Path(os.environ['RUNNER_TEMP'])/'coopanion-private'
    require(not p.is_symlink()); return p

def binding(d):
    require(os.environ.get('GITHUB_REPOSITORY')=='taikulayyds/Dafeiyu-Pet-build')
    require(os.environ.get('GITHUB_REF')==BRANCH and os.environ.get('GITHUB_EVENT_NAME')=='workflow_dispatch')
    require(os.environ.get('SOURCE_REPO')==REPO and os.environ.get('SOURCE_PATH')=='CoopanionSource')
    require(os.environ.get('SOURCE_SHA')==d['source_sha'])
    require(re.fullmatch(r'[0-9]+',os.environ.get('GITHUB_RUN_ID','')))
    require(os.environ.get('GITHUB_RUN_ATTEMPT')=='1')

def verify(b,r): require(len(b)==r['size'] and sha(b)==r['sha256'] and oid(b)==r['oid'])
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise Gate()
TRANSPORT={}
def transport_summary():
    out={}
    if TRANSPORT.get('operation') in {'PRIVATE_WORKFLOWS','PRIVATE_RUNS','PRIVATE_CONTENTS','PRIVATE_BLOB','PUBLIC_SUPPORT'}:out['operation']=TRANSPORT['operation']
    if TRANSPORT.get('category') in {'REQUEST','HTTP_ERROR','URL_ERROR','READ_OK'}:out['category']=TRANSPORT['category']
    if type(TRANSPORT.get('status')) is int and 100<=TRANSPORT['status']<=599:out['status']=TRANSPORT['status']
    return out
def download(url, headers, limit):
    operation='PUBLIC_SUPPORT'
    if url.startswith('https://api.github.com/repos/'+REPO+'/'):
        tail=url.split('/'+REPO+'/',1)[1]
        operation='PRIVATE_WORKFLOWS' if tail.startswith('actions/workflows') else 'PRIVATE_RUNS' if tail.startswith('actions/runs') else 'PRIVATE_CONTENTS' if tail.startswith('contents/') else 'PRIVATE_BLOB'
    TRANSPORT.clear();TRANSPORT.update(operation=operation,category='REQUEST')
    req=urllib.request.Request(url,headers=headers)
    try:
        with urllib.request.build_opener(NoRedirect).open(req,timeout=90) as f:
            b=f.read(limit+1); require(len(b)<=limit);TRANSPORT['category']='READ_OK';return b
    except urllib.error.HTTPError as e:
        TRANSPORT.update(category='HTTP_ERROR',status=int(e.code));raise Gate() from None
    except urllib.error.URLError:
        TRANSPORT['category']='URL_ERROR';raise Gate() from None

def prefetch(d):
    p=work(); require(not p.exists()); p.mkdir(mode=0o700)
    url='https://codeload.github.com/yxengram/Coopanion/tar.gz/'+UPSTREAM
    archive=p/'public.tar.gz'
    req=urllib.request.Request(url,headers={'User-Agent':'Coopanion-boundary'})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=120) as src, archive.open('xb') as dst:
        total=0
        while True:
            b=src.read(1048576)
            if not b: break
            total+=len(b); require(total<=536870912); dst.write(b)
    want={r['source']:r for r in d['upstream']}; require(len(want)==2082)
    found=set(); cache=p/'public-cache'; cache.mkdir(mode=0o700)
    prefix='Coopanion-'+UPSTREAM+'/'
    count=0; inflated=0
    with tarfile.open(archive,'r|gz') as t:
        for m in t:
            count+=1; inflated+=max(0,m.size); require(count<100000 and inflated<2147483648)
            require(m.name.startswith(prefix.rstrip('/')))
            rel=m.name[len(prefix):]
            if rel not in want: continue
            require(rel not in found and m.isfile() and not m.issym() and not m.islnk())
            r=want[rel]; require(m.size==r['size']); f=t.extractfile(m); require(f is not None)
            b=f.read(8388609); verify(b,r)
            out=cache/canonical(r['path']); out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(b)
            found.add(rel)
    require(found==set(want)); archive.unlink()

def fetch(d):
    binding(d); require('GH_TOKEN' in os.environ and len(os.environ['GH_TOKEN'])>0)
    p=work(); require((p/'public-cache').is_dir()); root=p/'CoopanionSource'; root.mkdir(mode=0o700)
    headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'Accept':'application/vnd.github+json','User-Agent':'Coopanion-boundary','X-GitHub-Api-Version':'2022-11-28'}
    # Private CI must really be disabled; no private code is executed during this fetch.
    ci=json.loads(download('https://api.github.com/repos/'+REPO+'/actions/workflows?per_page=100',headers,131072))
    require(ci.get('total_count')==1 and len(ci.get('workflows',[]))==1)
    wf=ci['workflows'][0]
    require(wf.get('id')==418806017 and wf.get('path')=='.github/workflows/build.yml' and wf.get('state')=='disabled_manually')
    runs=json.loads(download('https://api.github.com/repos/'+REPO+'/actions/runs?branch=test%2Fcoopanion-wk-coregraphics-20261206&per_page=1',headers,65536))
    require(runs.get('total_count')==0)
    from urllib.parse import quote
    for r in d['files']:
        path='CoopanionSource/'+canonical(r['path'])
        url='https://api.github.com/repos/'+REPO+'/contents/'+quote(path,safe='/')+'?ref='+d['source_sha']
        x=json.loads(download(url,headers,12000000))
        require(x.get('type')=='file' and x.get('path')==path and x.get('sha')==r['oid'])
        require(x.get('size')==r['size'])
        if x.get('encoding')=='none' and r['size']>1048576:
            x=json.loads(download('https://api.github.com/repos/'+REPO+'/git/blobs/'+r['oid'],headers,12000000))
            require(x.get('sha')==r['oid'] and x.get('size')==r['size'])
        require(x.get('encoding')=='base64' and isinstance(x.get('content'),str))
        b=base64.b64decode(x['content'].replace('\n',''),validate=True); verify(b,r)
        out=root/r['path']; out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(b)
    # No token survives this step; never execute downloaded code here.

def reconstruct(d):
    p=work(); root=p/'CoopanionSource'; dest=root/RESOURCE
    require(sha((dest/'files.json').read_bytes())==d['files_sha256'])
    require(sha((dest/'catalog.json').read_bytes())==d['catalog_sha256'])
    for r in d['upstream']:
        src=p/'public-cache'/r['path']; b=src.read_bytes(); verify(b,r)
        out=dest/r['path']; require(not out.exists()); out.parent.mkdir(parents=True,exist_ok=True); out.write_bytes(b)
    idx=json.loads((dest/'files.json').read_bytes())['files']
    actual={x.relative_to(dest).as_posix() for x in dest.rglob('*') if x.is_file()}
    require(actual==set(idx)|{'files.json'} and len(idx)==2089)
    for path,r in idx.items():
        canonical(path); f=dest/path; require(not f.is_symlink()); b=f.read_bytes()
        require(len(b)==r['size'] and sha(b)==r['sha256'])
    return root

def private_env():
    # Strict whitelist: never inherit GITHUB_TOKEN, GH_TOKEN, actions runtime credentials, etc.
    keys=('PATH','HOME','TMPDIR','DEVELOPER_DIR','SDKROOT','LANG','LC_ALL')
    return {k:os.environ[k] for k in keys if k in os.environ}

def execute(d):
    require('GH_TOKEN' not in os.environ and 'SOURCE_REPO_TOKEN' not in os.environ)
    root=reconstruct(d); p=work(); out=p/'out'
    env=private_env(); private_home=p/'home'; private_home.mkdir(mode=0o700); env['HOME']=str(private_home); env['TMPDIR']=str(p)
    cmd=[sys.executable,str(root/'build-tools/apple_gate.py'),'--source-root',str(root),'--roothide',str(p/'roothide'),'--output',str(out),'--simulator','booted','--source-sha',d['source_sha'],'--builder-sha',os.environ['GITHUB_SHA'],'--run-id',os.environ['GITHUB_RUN_ID'],'--nonce',d['nonce']]
    # Dependency data is pre-fetched and content-locked BEFORE secret injection.
    for r in d['support']:
        b=(p/'roothide'/canonical(r['path'])).read_bytes(); verify(b,r)
    with (p/'private.log').open('wb') as log:
        simulator=sim_start(p,env,log)
        try:
            cmd[cmd.index('--simulator')+1]=simulator
            result=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=log,timeout=1800)
        finally:
            subprocess.run(['xcrun','simctl','shutdown',simulator],env=env,stdout=log,stderr=log,timeout=60)
            subprocess.run(['xcrun','simctl','delete',simulator],env=env,stdout=log,stderr=log,timeout=60)
    require(result.returncode==0)
    receipt=bounded_json(out/'receipt.json',262144)
    runtime=bounded_json(out/'runtime/receipt.json',262144)
    from coopanion_evidence import validate
    d['coverage']=validate(d,receipt,runtime,os.environ)
    export(d,out)

def bounded_json(p,limit):
    require(p.is_file() and not p.is_symlink() and p.stat().st_size<=limit)
    return json.loads(p.read_bytes())

def sim_start(p,env,log):
    def run(args):
        r=subprocess.run(['xcrun','simctl']+args,env=env,stdout=subprocess.PIPE,stderr=log,timeout=180)
        require(r.returncode==0 and len(r.stdout)<1048576);return r.stdout
    runtimes=json.loads(run(['list','runtimes','--json']))['runtimes']
    available=sorted([r['identifier'] for r in runtimes if r.get('isAvailable') and r['identifier'].startswith('com.apple.CoreSimulator.SimRuntime.iOS-')])
    require(bool(available))
    udid=run(['create','Coopanion-'+os.environ['GITHUB_RUN_ID'],'com.apple.CoreSimulator.SimDeviceType.iPhone-16',available[-1]]).decode().strip()
    require(re.fullmatch('[A-Fa-f0-9-]{36}',udid))
    (p/'simulator-id').write_text(udid)
    run(['boot',udid]);run(['bootstatus',udid,'-b']);return udid

def export(d,out):
    artifacts=work()/'artifacts'; artifacts.mkdir(mode=0o700)
    records=[]
    # No fixture app, private manifest, raw receipt, log, DEB, source or archive is exported.
    for name in ('native/PetDFYCoopanion-arm64.dylib','native/PetDFYCoopanion-arm64e.dylib'):
        f=out/name; require(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<16777216)
        b=f.read_bytes(); require(b[:4] in (b'\xcf\xfa\xed\xfe',b'\xfe\xed\xfa\xcf'))
        target=artifacts/f.name; target.write_bytes(b); records.append({'name':f.name,'sha256':sha(b),'size':len(b)})
    r={'schema':1,'project':'Coopanion','status':'PASS','boundary':'Simulator-not-SpringBoard','source_sha':d['source_sha'],'source_manifest_sha256':sha(encoded(d['files'])),'lock_sha256':sha(LOCKPATH.read_bytes()),'public_sha':os.environ['GITHUB_SHA'],'run_id':os.environ['GITHUB_RUN_ID'],'run_attempt':1,'nonce':d['nonce'],'files_sha256':d['files_sha256'],'catalog_sha256':d['catalog_sha256'],'artifacts':records}
    r['runtimeEvidence']=d['coverage']
    b=encoded(r)+b'\n'; require(len(b)<8192); (artifacts/'receipt.json').write_bytes(b)

def support(d):
    require(isinstance(d.get('support'),list) and 0<len(d['support'])<30)
    base=work()/'roothide'; base.mkdir(mode=0o700)
    for r in d['support']:
        canonical(r['path']); require(r['url'].startswith('https://raw.githubusercontent.com/roothide/') and re.search(r'/[0-9a-f]{40}/',r['url']))
        b=download(r['url'],{'User-Agent':'Coopanion-boundary'},8388608); verify(b,r)
        f=base/r['path']; f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b)

def clean():
    p=work()
    if (p/'simulator-id').is_file():
        udid=(p/'simulator-id').read_text()
        if re.fullmatch('[A-Fa-f0-9-]{36}',udid):
            for action in ('shutdown','delete'):
                subprocess.run(['xcrun','simctl',action,udid],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=60)
    if p.exists(): shutil.rmtree(p)

def failure(phase):
    p=work();p.mkdir(mode=0o700,exist_ok=True);a=p/'artifacts'
    if a.exists():shutil.rmtree(a)
    a.mkdir(mode=0o700); category='boundary'; detail={}
    d=json.loads(LOCKPATH.read_bytes())
    try:
        from coopanion_failure import safe_detail
        gate=bounded_json(p/'out/receipt.json',262144)
        try:runtime=bounded_json(p/'out/runtime/receipt.json',262144)
        except Exception:runtime={}
        detail=safe_detail(gate,runtime,d,os.environ)
        category=detail.get('apple_category','boundary')
    except Exception:pass
    r={'schema':1,'status':'FAIL','phase':phase,'category':category,'detail':detail,'run_id':os.environ.get('GITHUB_RUN_ID',''),'run_attempt':int(os.environ.get('GITHUB_RUN_ATTEMPT','0')),'public_sha':os.environ.get('GITHUB_SHA',''),'source_sha':d.get('source_sha',''),'nonce':d.get('nonce',''),'lock_sha256':sha(LOCKPATH.read_bytes())}
    r['transport']=transport_summary()
    (a/'receipt.json').write_bytes(encoded(r)+b'\n')
    return category

def main():
    os.umask(0o077); phase=sys.argv[1] if len(sys.argv)==2 and sys.argv[1] in ('prefetch','fetch','execute','clean') else 'invalid'
    try:
        require(phase in ('prefetch','fetch','execute','clean'))
        if phase=='clean': clean()
        else:
            d=lock_read()
            if phase=='prefetch': prefetch(d); support(d)
            elif phase=='fetch': fetch(d)
            else: execute(d)
        print('COOPANION phase='+phase+' category=ok')
    except BaseException:
        # No exception repr, subprocess stderr, path, URL, token or source snippets.
        category='boundary'
        try:
            if phase not in ('clean','invalid'):category=failure(phase)
        except Exception:pass
        print('COOPANION phase='+phase+' category='+category); return 1
    return 0
if __name__=='__main__': sys.exit(main())
