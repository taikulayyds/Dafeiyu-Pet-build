#!/usr/bin/env python3
"""Isolated private Addon build; emits only validated binaries and bounded receipt."""
import base64, hashlib, json, os, pathlib, re, shutil, stat, subprocess, sys, tempfile, threading, urllib.error, urllib.parse, urllib.request

from mode_phase import classify as classify_mode_phase

REPO = 'taikulayyds/petdfyvoice-reconstructed'
SOURCE_DIR = 'petdfy-addon'
ENTRY = 'scripts/build_preferences_macos.py'
PREFS = 'PetDFYAddonPrefs'
BRIDGE = 'ZZZZZZPetDFYAddonSettingsBridge.dylib'
FILES = (PREFS, BRIDGE)
INSTALL_IDS = {PREFS: '/Library/PreferenceBundles/PetDFYAddonPrefs.bundle/PetDFYAddonPrefs', BRIDGE: '/Library/MobileSubstrate/DynamicLibraries/ZZZZZZPetDFYAddonSettingsBridge.dylib'}
SIGN_IDS = {PREFS: 'com.petdfy.addon.preferences', BRIDGE: 'com.petdfy.addon.settingsbridge'}
MAX_FILES, MAX_SOURCE, MAX_FILE = 2000, 300*1024*1024, 50*1024*1024
MAX_BINARY, MAX_RECEIPT, MAX_LOG = 128*1024*1024, 16*1024, 4*1024*1024
ARTIFACT_DIR = 'petdfy-addon-ui-test9-artifacts'
class GateError(Exception):
    def __init__(self, stage, category):
        self.stage, self.category = stage, category

def fail(stage, category='rejected'):
    raise GateError(stage, category)

def validate_inputs(repo, sha, path):
    if repo != REPO: fail('input', 'repo')
    if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}', sha): fail('input', 'sha')
    if path != SOURCE_DIR: fail('input', 'path')
    return repo, sha, path

def safe_rel(name):
    if not isinstance(name, str) or not name or '\\' in name or '\x00' in name or name.startswith('/'):
        fail('fetch', 'path')
    parts = name.split('/')
    if any(p in ('', '.', '..') or any(ord(c) < 32 for c in p) for p in parts): fail('fetch', 'path')
    return parts

def validate_api_path(path):
    root='/repos/'+REPO
    if not isinstance(path,str) or '\n' in path or '\r' in path: fail('fetch','api-path')
    path_only,sep,query=path.partition('?')
    if path_only!=root and not path_only.startswith(root+'/'): fail('fetch','api-path')
    if any(p in ('','.','..') for p in path_only.split('/')[1:]) or (sep and query!='recursive=1'): fail('fetch','api-path')
    return path

def api_json(path, token):
    validate_api_path(path)
    req = urllib.request.Request('https://api.github.com'+path, headers={
        'Authorization': 'Bearer '+token, 'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'petdfy-addon-builder'})
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            b = r.read(24*1024*1024+1)
    except Exception:
        fail('fetch', 'api')
    if len(b) > 24*1024*1024: fail('fetch', 'api-size')
    try: return json.loads(b)
    except Exception: fail('fetch', 'api-json')

def write_private_file(root, rel, data, mode):
    parts = safe_rel(rel); cur = root
    for part in parts[:-1]:
        cur = cur / part
        if cur.exists() or cur.is_symlink():
            if cur.is_symlink() or not cur.is_dir(): fail('fetch', 'tree')
        else: cur.mkdir(mode=0o700)
    p = cur / parts[-1]
    flags = os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os, 'O_NOFOLLOW', 0)
    try: fd = os.open(p, flags, 0o700 if mode == '100755' else 0o600)
    except Exception: fail('fetch', 'write')
    with os.fdopen(fd, 'wb') as f: f.write(data)
    if mode == '100755': p.chmod(0o700)

def materialize_tree(root, entries, blob_getter):
    selected = []
    prefix = SOURCE_DIR + '/'
    for e in entries:
        name = e.get('path')
        if not isinstance(name, str): fail('fetch', 'tree')
        if name == SOURCE_DIR: continue
        if not name.startswith(prefix): continue
        rel = name[len(prefix):]; safe_rel(rel)
        if e.get('type') == 'tree': continue
        if e.get('type') != 'blob' or e.get('mode') not in ('100644','100755'): fail('fetch', 'link-or-mode')
        size = e.get('size'); oid = e.get('sha')
        if type(size) is not int or size < 0 or size > MAX_FILE or not re.fullmatch(r'[0-9a-f]{40}', str(oid)): fail('fetch', 'size-or-sha')
        selected.append((rel,e))
    if not selected or len(selected) > MAX_FILES or sum(e['size'] for _,e in selected) > MAX_SOURCE: fail('fetch', 'tree-size')
    for rel,e in selected:
        data = blob_getter(e['sha'])
        if not isinstance(data, bytes) or len(data) != e['size']: fail('fetch', 'blob-size')
        if hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest() != e['sha']: fail('fetch', 'blob-hash')
        write_private_file(root, rel, data, e['mode'])
    return len(selected)

def fetch_private_source(repo, sha, token, runner_temp):
    validate_inputs(repo, sha, SOURCE_DIR)
    if not token or len(token) > 4096: fail('fetch', 'credential')
    meta = api_json('/repos/'+REPO, token)
    if meta.get('private') is not True: fail('fetch', 'repo-policy')
    commit = api_json('/repos/'+REPO+'/commits/'+sha, token)
    if commit.get('sha') != sha: fail('fetch', 'commit')
    tree_sha = commit.get('commit',{}).get('tree',{}).get('sha')
    if not isinstance(tree_sha,str) or not re.fullmatch(r'[0-9a-f]{40}',tree_sha): fail('fetch','tree')
    tree = api_json('/repos/'+REPO+'/git/trees/'+tree_sha+'?recursive=1', token)
    if tree.get('truncated') is not False or not isinstance(tree.get('tree'),list): fail('fetch','tree')
    temp = pathlib.Path(runner_temp).resolve(strict=True)
    root = temp/'petdfy-addon-private-source'
    if root.exists() or root.is_symlink(): fail('fetch','staging-exists')
    root.mkdir(mode=0o700)
    def blob(oid):
        obj=api_json('/repos/'+REPO+'/git/blobs/'+oid,token)
        if obj.get('sha') != oid or obj.get('encoding') != 'base64' or not isinstance(obj.get('content'),str): fail('fetch','blob')
        try:
            clean=''.join(obj['content'].split())
            return base64.b64decode(clean,validate=True)
        except Exception: fail('fetch','blob-base64')
    project=root/SOURCE_DIR
    project.mkdir(mode=0o700)
    materialize_tree(project,tree['tree'],blob)
    entry=project/ENTRY
    if not project.is_dir() or project.is_symlink() or not entry.is_file() or entry.is_symlink(): fail('fetch','entry')
    return root, project

def build_environment(temp):
    home=pathlib.Path(temp)/'petdfy-addon-build-home'
    tmp=pathlib.Path(temp)/'petdfy-addon-build-tmp'
    home.mkdir(mode=0o700); tmp.mkdir(mode=0o700)
    # Deliberate allowlist: no GH/GITHUB/ACTIONS token, secret, key, or git config.
    return {'PATH':'/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:/usr/local/bin',
            'HOME':str(home),'TMPDIR':str(tmp),'LANG':'C','LC_ALL':'C'}

def _strict_json_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj: raise ValueError()
        obj[key]=value
    return obj

def _native_manifest_digest(project):
    root=pathlib.Path(project)
    paths=[p for p in (root/'preferences').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths += [root/'scripts'/n for n in ('build_preferences_macos.py','run_native_gui.py','run_native_lifecycle.py','validate_preferences.py','component_contract.py','vendor/metadata_audit.py','vendor/signature_primitives.py')]
    manifest={}
    for p in sorted(paths):
        if p.is_symlink() or not p.is_file(): raise ValueError()
        manifest[p.relative_to(root).as_posix()]=hashlib.sha256(p.read_bytes()).hexdigest()
    raw=(json.dumps(manifest,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
    return hashlib.sha256(raw).hexdigest()

def classify_native_failure(project,log_path):
    # Line-to-enum mapping is valid ONLY for this immutable, reviewed runner.
    script=pathlib.Path(project)/'scripts/run_native_gui.py'
    try:
        if hashlib.sha256(script.read_bytes()).hexdigest()!='387e9687b161eda1544e24bf659214b1c8b557b018d3d53f2b33f6ee78393643': return 'native-fixture'
        if hashlib.sha256((pathlib.Path(project)/'preferences/tests/native_gui/main.m').read_bytes()).hexdigest()!='2fd49a3509c3eea21fa0790f4678a653f66ffb4cfb38850789868b10577ee8bc': return 'native-fixture'
        progress_evidence=pathlib.Path(project)/'artifacts/native-progress-diagnostic.json'
        if progress_evidence.exists() or progress_evidence.is_symlink():
            if progress_evidence.is_symlink() or not progress_evidence.is_file() or progress_evidence.stat().st_size>1024: return 'native-progress-invalid'
            e=json.loads(progress_evidence.read_bytes(),object_pairs_hook=_strict_json_object)
            if type(e) is not dict or set(e)!={'schema_version','code','nonce','source_manifest_sha256','detail'}: return 'native-progress-invalid'
            if type(e['schema_version']) is not int or e['schema_version']!=1 or type(e['code']) is not str or e['code'] not in ('timeout','progress-missing','progress-invalid'): return 'native-progress-invalid'
            if type(e['nonce']) is not str or re.fullmatch(r'[0-9a-f]{48}',e['nonce']) is None or type(e['source_manifest_sha256']) is not str or re.fullmatch(r'[0-9a-f]{64}',e['source_manifest_sha256']) is None: return 'native-progress-invalid'
            if _native_manifest_digest(project)!=e['source_manifest_sha256']: return 'native-progress-invalid'
            detail=e['detail']
            if e['code']!='timeout':
                if detail is not None: return 'native-progress-invalid'
                return 'native-timeout-'+e['code']
            keys={'case_index','phase','sequence','site','mask','appearances','calls','rejects'}
            if type(detail) is not dict or set(detail)!=keys or any(type(v) is not int for v in detail.values()): return 'native-progress-invalid'
            i=detail['case_index'];phase=detail['phase']
            if not 0<=i<=10 or not 1<=phase<=16 or (phase==1 and i!=0) or (phase==14 and i!=10) or (phase!=14 and i>9): return 'native-progress-invalid'
            if not 1<=detail['sequence']<=1024 or not 0<=detail['site']<=18 or not 0<=detail['mask']<=1023 or any(not 0<=detail[k]<=255 for k in ('appearances','calls','rejects')): return 'native-progress-invalid'
            return 'native-timeout-case-%d-phase-%d-site-%d-mask-%d-appearances-%d-calls-%d-rejects-%d'%(i,phase,detail['site'],detail['mask'],detail['appearances'],detail['calls'],detail['rejects'])
        evidence=pathlib.Path(project)/'artifacts/native-result-diagnostic.json'
        if evidence.exists() or evidence.is_symlink():
            if evidence.is_symlink() or not evidence.is_file() or evidence.stat().st_size>256: return 'native-fixture'
            e=json.loads(evidence.read_bytes())
            if type(e) is not dict or set(e)!={'schema_version','code','case_index','detail'}: return 'native-fixture'
            if type(e['schema_version']) is not int or e['schema_version']!=2: return 'native-fixture'
            code=e['code']; index=e['case_index']; detail=e['detail']
            if type(code) is not str or code not in ('read','json','schema','status','case-index','nonce','digest','count'): return 'native-fixture'
            if index is not None:
                if code!='status' or type(index) is not int or not 0<=index<10: return 'native-fixture'
                if type(detail) is not dict or set(detail)!={'site','mask','appearances','calls','rejects'} or any(type(v) is not int for v in detail.values()): return 'native-fixture'
                sites={1:{2},2:{3},3:{0,1,2,3,5},4:{5},5:{0,1},6:{2,3},7:{4,6,7,8,9},8:{0},9:{1},10:{2},11:{3},12:{4},13:{5},14:{5},15:{6},16:{7},17:{8},18:{9}}
                if index not in sites.get(detail['site'],set()) or not 0<=detail['mask']<=1023 or any(not 0<=detail[k]<=255 for k in ('appearances','calls','rejects')): return 'native-fixture'
                return 'native-result-status-case-%d-site-%d-mask-%d-appearances-%d-calls-%d-rejects-%d'%(index,detail['site'],detail['mask'],detail['appearances'],detail['calls'],detail['rejects'])
            if detail is not None:return 'native-fixture'
            return 'native-result-'+code
        p=pathlib.Path(log_path)
        if p.is_symlink() or p.stat().st_size>MAX_LOG: return 'native-fixture'
        raw=p.read_text(errors='replace')
        stages={73: 'native-host', 89: 'native-runtime-list', 91: 'native-runtime-unavailable', 93: 'native-device-types', 94: 'native-device-unavailable', 97: 'native-create', 98: 'native-boot', 99: 'native-toolchain', 104: 'native-compile', 105: 'native-sign-install', 106: 'native-container', 109: 'native-launch', 125: 'native-timeout', 132: 'native-source-changed'}
        seen=re.findall(r'run_native_gui\.py\", line ([0-9]{1,4}), in main',raw)
        return stages.get(int(seen[-1]),'native-fixture') if seen else 'native-fixture'
    except Exception: return 'native-fixture'

def classify_private_build_failure(project):
    out=pathlib.Path(project)/'artifacts'
    fixture=out/'uikit-fixture.json'
    try:
        if fixture.is_symlink() or fixture.stat().st_size>4096: return 'native-fixture'
        f=json.loads(fixture.read_text())
        if (f.get('platform'),f.get('framework'),f.get('status'),f.get('cases'))!=('iOS Simulator','UIKit','PASS',10): return 'native-fixture'
    except Exception: return 'native-fixture'
    trace=out/'build-commands.json'
    if not trace.exists(): return 'build-setup'
    try:
        if trace.is_symlink() or trace.stat().st_size>65536: return 'build-unknown'
        rows=json.loads(trace.read_text())
        if not isinstance(rows,list) or not 1<=len(rows)<=64: return 'build-unknown'
        failed=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={'label','argv','exit'}: return 'build-unknown'
            label=row['label']; argv=row['argv']; code=row['exit']
            if not isinstance(label,str) or not isinstance(argv,list) or len(argv)>128 or any(not isinstance(x,str) or len(x)>4096 for x in argv) or type(code) is not int: return 'build-unknown'
            if not re.fullmatch(r'(?:prefs|bridge)-(?:arm64|arm64e)-[A-Za-z0-9_.-]{1,100}|(?:prefs|bridge)-(?:lipo|sign|validate)',label): return 'build-unknown'
            if code!=0: failed.append(label)
        if len(failed)>1: return 'build-unknown'
        if not failed: return 'build-postcheck'
        label=failed[0]
        for suffix,category in (('-link','device-link'),('-lipo','device-lipo'),('-sign','device-sign'),('-validate','device-validation')):
            if label.endswith(suffix): return category
        return 'device-compile'
    except Exception: return 'build-unknown'

def execute_private(command, cwd, env, log_path, timeout=900, sandbox=True):
    if sandbox and sys.platform != 'darwin': fail('compile','not-macos')
    if sandbox and not pathlib.Path('/usr/bin/sandbox-exec').is_file(): fail('compile','sandbox-unavailable')
    cmd=list(command)
    if sandbox: cmd=['/usr/bin/sandbox-exec','-p','(version 1) (allow default) (deny network*)',*cmd]
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0)
    try: fd=os.open(log_path,flags,0o600)
    except Exception: fail('compile','log-create')
    os.chmod(log_path,0o600)
    try:
        proc=subprocess.Popen(cmd,cwd=str(cwd),env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,close_fds=True)
    except Exception:
        os.close(fd); fail('compile','launch')
    state={'bytes':0,'overflow':False}
    def drain():
        with os.fdopen(fd,'wb') as out:
            while True:
                chunk=proc.stdout.read(65536)
                if not chunk: break
                if state['bytes']+len(chunk)>MAX_LOG:
                    state['overflow']=True
                    try: proc.kill()
                    except Exception: pass
                elif not state['overflow']:
                    out.write(chunk); state['bytes']+=len(chunk)
    reader=threading.Thread(target=drain,daemon=True); reader.start()
    timed=False
    try: rc=proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed=True
        try: proc.kill()
        except Exception: pass
        rc=proc.wait()
    reader.join()
    if rc != 0 or timed or state['overflow']:
        try:
            from lifecycle_context import context as lifecycle_context
            print(lifecycle_context(cwd,env.get('PETDFY_SOURCE_SHA',''),_native_manifest_digest),flush=True)
        except Exception:
            pass
        try:
            from failure_context import context
            print(context(cwd,env.get('PETDFY_SOURCE_SHA',''),_native_manifest_digest,log_path),flush=True)
        except Exception:
            try:
                print('ADDON_FAILURE_CONTEXT binding=invalid mode=unread phase=none log=unread frames=none',flush=True)
            except Exception:
                pass
    if timed: fail('compile','timeout')
    if state['overflow']: fail('compile','log-limit')
    if rc != 0:
        mode_category=classify_mode_phase(cwd,env.get('PETDFY_SOURCE_SHA',''),_native_manifest_digest,log_path)
        if mode_category: fail('compile',mode_category)
        category=classify_private_build_failure(cwd)
        if category=='native-fixture': category=classify_native_failure(cwd,log_path)
        fail('compile',category)

def valid_version(s, sdk=False):
    if not isinstance(s,str) or len(s)>100 or any(ord(c)<32 for c in s): return False
    if sdk: return re.fullmatch(r'[0-9]{1,2}\.[0-9]{1,2}(?:\.[0-9]{1,2})?',s) is not None
    return re.fullmatch(r'Apple clang version [0-9]+(?:\.[0-9]+){1,3}(?: \([A-Za-z0-9._ -]{1,48}\))?',s) is not None

def get_toolchain():
    try:
        c=subprocess.run(['xcrun','--find','clang'],capture_output=True,check=True,text=True,timeout=20).stdout.strip()
        ver=subprocess.run([c,'--version'],capture_output=True,check=True,text=True,timeout=20).stdout.splitlines()[0].strip()
        sdk=subprocess.run(['xcrun','--sdk','iphoneos','--show-sdk-version'],capture_output=True,check=True,text=True,timeout=20).stdout.strip()
    except Exception: fail('toolchain','unavailable')
    if not valid_version(ver) or not valid_version(sdk,True): fail('toolchain','version')
    return {'clang_version':ver,'iphoneos_sdk':sdk}

FAT_MAGIC=0xcafebabe; FAT_MAGIC_64=0xcafebabf; CPU_ARM64=0x0100000c

def cstring(buf, start, limit):
    if start<0 or limit<start or limit>len(buf): fail('validate','bounds')
    end=buf.find(b'\0',start,limit)
    if end<0: fail('validate','cstring')
    try: return buf[start:end].decode('utf-8')
    except Exception: fail('validate','encoding')

def parse_fat(data):
    if len(data)<8: fail('validate','macho')
    magic,n=__import__('struct').unpack_from('>II',data,0)
    if magic not in (FAT_MAGIC,FAT_MAGIC_64) or n!=2: fail('validate','fat-arch')
    import struct
    pos=8; parts={}; ranges=[]
    for _ in range(n):
        if magic==FAT_MAGIC:
            if pos+20>len(data): fail('validate','fat-bounds')
            cpu,sub,off,size,align=struct.unpack_from('>IIIII',data,pos); res=0; pos+=20
        else:
            if pos+32>len(data): fail('validate','fat-bounds')
            cpu,sub,off,size,align,res=struct.unpack_from('>IIQQII',data,pos); pos+=32
        if res!=0 or align>63: fail('validate','fat-arch')
        arch='arm64' if sub==0 else 'arm64e' if sub==0x80000002 else ''
        if cpu!=CPU_ARM64 or arch in parts or not arch or size<32 or off+size>len(data): fail('validate','fat-arch')
        if off % (1<<align): fail('validate','fat-align')
        ranges.append((off,off+size)); parts[arch]=data[off:off+size]
    if set(parts)!= {'arm64','arm64e'}: fail('validate','fat-arch')
    ranges.sort()
    if ranges[0][0]<pos or ranges[0][1]>ranges[1][0]: fail('validate','fat-overlap')
    return parts

def check_code_signature(data, off, size, expected_id, linkedit):
    import struct
    if off<32 or size<20 or off+size!=len(data): fail('validate','signature-bounds')
    if linkedit is None or off<linkedit[0] or off+size>linkedit[0]+linkedit[1]: fail('validate','signature-linkedit')
    blob=data[off:off+size]
    magic,length,count=struct.unpack_from('>III',blob,0)
    if magic!=0xfade0cc0 or not 12<=length<=size or count<1 or count>32 or 12+count*8>length or any(blob[length:]): fail('validate','signature-superblob')
    slots={};ranges=[]
    for i in range(count):
        typ,boff=struct.unpack_from('>II',blob,12+8*i)
        if typ in slots or boff<12+count*8 or boff+8>length: fail('validate','signature-index')
        bm,bl=struct.unpack_from('>II',blob,boff)
        if bl<8 or boff+bl>length or any(max(boff,a)<min(boff+bl,a+n) for a,n in ranges): fail('validate','signature-overlap')
        if struct.unpack_from('>I',blob,boff)[0]!=bm: fail('validate','signature-magic')
        slots[typ]=blob[boff:boff+bl];ranges.append((boff,bl))
    cursor=12+count*8
    for start,nbytes in sorted(ranges):
        if start<cursor or any(blob[cursor:start]): fail('validate','signature-padding')
        cursor=start+nbytes
    if any(blob[cursor:length]): fail('validate','signature-padding')
    alts={k for k in slots if 0x1000<=k<=0x1005}
    if set(slots)-({0,2,5,7}|alts) or 0 not in slots: fail('validate','signature-slots')
    special={k:slots[k] for k in (2,5,7) if k in slots}
    special_magic={2:0xfade0c01,5:0xfade7171,7:0xfade7172}
    for k,v in special.items():
        if len(v)<8 or struct.unpack_from('>I',v,0)[0]!=special_magic[k]: fail('validate','signature-special-blob')
    idents=[];has_sha256=False
    version_min={0x20001:44,0x20100:48,0x20200:52,0x20300:64,0x20400:88,0x20500:96,0x20600:108}
    for slot in sorted({0}|alts):
        cd=slots[slot]
        if len(cd)<44: fail('validate','codedir-header')
        cm,cl,ver,cdflags,hoff,ioff,ns,nc,limit=struct.unpack_from('>9I',cd,0)
        hs,ht,platform,pg=struct.unpack_from('>4B',cd,36)
        if cm!=0xfade0c02 or cl!=len(cd) or ver not in version_min or pg>16 or platform!=0 or cdflags not in (0,2,0x20000,0x20002): fail('validate','codedir-version-flags')
        minlen=max(n for v,n in version_min.items() if ver>=v)
        if len(cd)<minlen: fail('validate','codedir-version-size')
        hash_info={1:(hashlib.sha1,20),2:(hashlib.sha256,32),3:(hashlib.sha256,20),4:(hashlib.sha384,48)}
        if ht not in hash_info or hs!=hash_info[ht][1]: fail('validate','codedir-hash-type')
        if ht==2: has_sha256=True
        if ver>=0x20100 and struct.unpack_from('>I',cd,44)[0]!=0: fail('validate','codedir-scatter')
        if ver>=0x20200 and struct.unpack_from('>I',cd,48)[0]!=0: fail('validate','codedir-team')
        if ver>=0x20300:
            if struct.unpack_from('>I',cd,52)[0]!=0: fail('validate','codedir-reserved')
            lim64=struct.unpack_from('>Q',cd,56)[0]
            if limit==0xffffffff and lim64==0: fail('validate','codedir-limit64')
            if lim64: limit=lim64
        if ver>=0x20400:
            execbase,execsize,execflags=struct.unpack_from('>QQQ',cd,64)
            if execbase+execsize>limit or execflags!=0: fail('validate','codedir-exec-segment')
        if ver>=0x20500 and struct.unpack_from('>II',cd,88)!=(0,0): fail('validate','codedir-runtime-preencrypt')
        if ver>=0x20600 and any(cd[96:108]): fail('validate','codedir-linkage')
        pagesz=(1<<pg) if pg else max(limit,1)
        hashbase=hoff-ns*hs
        if limit!=off or nc!=((limit+pagesz-1)//pagesz) or hashbase<minlen or hoff+nc*hs>cl: fail('validate','codedir-layout')
        if not minlen<=ioff<hashbase: fail('validate','codedir-identifier')
        ident_end=cd.find(b'\0',ioff,hashbase)
        ident=cstring(cd,ioff,hashbase)
        if ident!=expected_id or any(cd[ident_end+1:hashbase]): fail('validate','signature-identifier')
        idents.append(ident)
        algo=hash_info[ht][0]; pagesz=(1<<pg) if pg else max(limit,1)
        for idx in range(nc):
            start=idx*pagesz; actual=algo(data[start:min(start+pagesz,limit)]).digest()[:hs]
            if actual!=cd[hoff+idx*hs:hoff+(idx+1)*hs]: fail('validate','codedir-page-hash')
        if any(cd[hoff+nc*hs:]): fail('validate','codedir-trailing-data')
        if any(slot>ns for slot in special): fail('validate','codedir-special-coverage')
        for idx in range(1,ns+1):
            stored=cd[hoff-idx*hs:hoff-(idx-1)*hs]; embedded=special.get(idx)
            if not any(stored):
                if embedded is not None: fail('validate','codedir-special-empty')
            elif embedded is None or algo(embedded).digest()[:hs]!=stored: fail('validate','codedir-special-hash')
    if not has_sha256: fail('validate','codedir-required-sha256')
    return True


SUBSTRATE_PATH = '@loader_path/.jbroot/usr/lib/libsubstrate.dylib'
CANONICAL_DEPENDENCIES = {
    '/System/Library/Frameworks/Foundation.framework/Foundation': 'Foundation',
    '/System/Library/Frameworks/UIKit.framework/UIKit': 'UIKit',
    '/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation': 'CoreFoundation',
    '/System/Library/PrivateFrameworks/Preferences.framework/Preferences': 'Preferences',
    '/usr/lib/libobjc.A.dylib': 'objc',
    '/usr/lib/libSystem.B.dylib': 'system',
}

def _dependency_audit(data, bridge):
    """Bounded dependency/import audit only; never verifies or bypasses signatures.

    Shared by production parse_slice and dependency-parser unit tests. Chained
    import format 1 is supported; pointer formats (including 12) are not decoded.
    """
    import struct
    def reject(category='dependency-layout'):
        fail('validate',category)
    def span(off,size,limit=None):
        if off<0 or size<0 or off>len(data) or size>len(data)-off:
            reject()
        if limit is not None and off+size>limit: reject()
    def read(fmt,off,limit=None):
        span(off,struct.calcsize(fmt),limit)
        return struct.unpack_from(fmt,data,off)
    def name(off,limit,controls=False):
        span(off,0,limit)
        value=cstring(data,off,limit)
        if not value or (not controls and any(ord(c)<32 for c in value)):
            reject('dependency-name')
        return value
    def disjoint(a,z,b,n):
        return a+z<=b or b+n<=a

    magic,cpu,sub,kind,count,size,flags,reserved=read('<8I',0)
    if magic!=0xfeedfacf or cpu!=CPU_ARM64 or kind!=6 or not 0<count<=4096:
        reject('macho-header')
    end=32+size; span(32,size)
    deps=[]; commands=[]; fixups=[]; symtabs=[]; pos=32
    for _ in range(count):
        cmd,z=read('<II',pos,end)
        if z<8 or z%8: reject('load-command')
        span(pos,z,end)
        if cmd&0x7fffffff in (0xc,0x18,0x1f,0x20,0x23):
            if z<24: reject('dylib-command')
            start=read('<I',pos+8,pos+z)[0]
            if not 24<=start<z: reject('dylib-command')
            deps.append(name(pos+start,pos+z)); commands.append(cmd)
        elif cmd==0x80000034:
            if z!=16: reject('chained-fixups-command')
            fixups.append(read('<II',pos+8,pos+z))
        elif cmd==2:
            if z!=24: reject('symtab')
            symtabs.append(read('<4I',pos+8,pos+z))
        pos+=z
    if pos!=end: reject('load-command')
    if len(deps)!=len(set(deps)): reject('dependency-set')
    families=[]
    for dep,cmd in zip(deps,commands):
        if cmd!=0xc: reject('dependency-command')
        family=CANONICAL_DEPENDENCIES.get(dep)
        if dep==SUBSTRATE_PATH and bridge: family='Substrate'
        if family is None: reject('dependency')
        families.append(family)
    required={'Foundation','UIKit','CoreFoundation','Preferences'}|({'Substrate'} if bridge else set())
    if not required.issubset(families): reject('dependency-set')
    if len(fixups)!=1 or len(symtabs)!=1: reject('dependency-tables')
    base,length=fixups[0]; span(base,length)
    if base<end or length<28: reject('chained-fixups-bounds')
    limit=base+length
    version,starts,imports,symbols,n,fmt,sfmt=read('<7I',base,limit)
    if (version,fmt,sfmt)!=(0,1,0): reject('chained-import-format')
    if not 28<=starts<imports<=symbols<=length: reject('chained-fixups-offset')
    if n>1000000 or n*4>symbols-imports: reject('chained-import-bounds')
    # Validate starts containers, but deliberately do not traverse pointer chains.
    segments=read('<I',base+starts,base+imports)[0]
    table_end=starts+4+segments*4
    if segments>4096 or table_end>imports: reject('chained-starts')
    regions=[]
    for i in range(segments):
        rel=read('<I',base+starts+4+i*4,base+imports)[0]
        if not rel: continue
        at=base+starts+rel
        if at<base+table_end: reject('chained-starts')
        z=read('<I',at,base+imports)[0]
        if z<22: reject('chained-starts')
        span(at,z,base+imports)
        pages=read('<H',at+20,at+z)[0]
        if 22+pages*2>z or any(not disjoint(at,z,a,b) for a,b in regions):
            reject('chained-starts')
        regions.append((at,z))
    chained=[]; seen=set()
    for i in range(n):
        value=read('<I',base+imports+4*i,base+symbols)[0]
        ordinal=value&255
        if ordinal>=128: ordinal-=256
        if ordinal not in (-3,-2,-1,0) and not 1<=ordinal<=len(deps):
            reject('dependency-ordinal')
        symbol=name(base+symbols+(value>>9),limit)
        if symbol in seen: reject('dependency-import-duplicate')
        seen.add(symbol)
        if symbol=='_MSHookMessageEx':
            chained.append((ordinal,bool(value&256)))
    symoff,nsyms,stroff,strsize=symtabs[0]
    if nsyms>1000000: reject('symtab-bounds')
    span(symoff,nsyms*16); span(stroff,strsize)
    if symoff<end or stroff<symoff+nsyms*16:
        reject('dependency-symtab-layout')
    if not disjoint(symoff,nsyms*16,base,length) or not disjoint(stroff,strsize,base,length):
        reject('dependency-symtab-layout')
    nlist=[]; seen=set()
    for i in range(nsyms):
        idx,typ,sect,desc,value=read('<IBBHQ',symoff+16*i)
        if idx>=strsize: reject('symtab-bounds')
        if not idx: continue
        symbol=name(stroff+idx,stroff+strsize,controls=True)
        if symbol=='_MSHookMessageEx' or (not typ&0xe0 and typ&0x0e==0):
            if symbol in seen: reject('dependency-symbol-duplicate')
            seen.add(symbol)
        if symbol=='_MSHookMessageEx':
            nlist.append((desc>>8,bool(desc&0xc0),typ,sect,value))
    ordinal=deps.index(SUBSTRATE_PATH)+1 if bridge else None
    if bridge:
        if chained!=[(ordinal,False)] or nlist!=[(ordinal,False,1,0,0)]:
            reject('dependency-binding')
    elif chained or nlist:
        reject('dependency-binding')
    return {'families':sorted(set(families)-{'objc','system'}),
            'substrate_ordinal':ordinal,'chained_hook':chained,'nlist_hook':nlist,
            'chained_import_format':fmt,'chained_import_count':n}

def parse_slice(data, expected_install, expected_sign, bridge, arch):
    import struct
    if len(data)<32: fail('validate','macho-header')
    magic,cpu,sub,filetype,ncmds,szcmds,flags,res=struct.unpack_from('<IiiIIIII',data,0)
    sub &= 0xffffffff
    if magic!=0xfeedfacf or cpu!=CPU_ARM64 or filetype!=6 or ncmds==0 or ncmds>4096: fail('validate','macho-header')
    expected_sub=0 if arch=='arm64' else 0x80000002
    if sub!=expected_sub: fail('validate','arch-mismatch')
    end=32+szcmds
    if end>len(data): fail('validate','load-commands')
    pos=32; deps=[]; dep_commands=[]; ids=[]; build=[]; sigs=[]; sym=None; objc_sizes=[]; linkedit=[]; fixups=[]
    for _ in range(ncmds):
        if pos+8>end: fail('validate','load-command')
        cmd,csz=struct.unpack_from('<II',data,pos)
        if csz<8 or pos+csz>end: fail('validate','load-command')
        base=cmd&0x7fffffff
        if base in (0xc,0xd,0x18,0x1f,0x20,0x23):
            if csz<24: fail('validate','dylib-command')
            no=struct.unpack_from('<I',data,pos+8)[0]
            name=cstring(data,pos+no,pos+csz)
            if base==0xd: ids.append(name)
            else:
                deps.append(name); dep_commands.append(cmd)
        elif cmd==0x80000034:
            if csz!=16: fail('validate','chained-fixups-command')
            fixups.append(struct.unpack_from('<II',data,pos+8))
        elif cmd==0x32:
            if csz<24: fail('validate','build-command')
            platform,minos,sdk,nt=struct.unpack_from('<IIII',data,pos+8)
            if 24+nt*8>csz: fail('validate','build-command')
            build.append((platform,minos,sdk))
        elif cmd==0x1d:
            if csz<16: fail('validate','signature-command')
            sigs.append(struct.unpack_from('<II',data,pos+8))
        elif cmd==2:
            if sym is not None or csz<24: fail('validate','symtab')
            sym=struct.unpack_from('<IIII',data,pos+8)
        elif cmd==0x19:
            if csz<72: fail('validate','segment')
            segname=data[pos+8:pos+24].split(b'\0')[0]
            fileoff,filesize=struct.unpack_from('<QQ',data,pos+40)
            if fileoff+filesize>len(data): fail('validate','segment-bounds')
            if segname==b'__LINKEDIT': linkedit.append((fileoff,filesize))
            nsects=struct.unpack_from('<I',data,pos+64)[0]
            if 72+nsects*80>csz: fail('validate','segment')
            for j in range(nsects):
                sp=pos+72+j*80
                sn=data[sp:sp+16].split(b'\0')[0]
                ssz=struct.unpack_from('<Q',data,sp+40)[0]
                if sn==b'__objc_classlist': objc_sizes.append(ssz)
        pos+=csz
    if pos!=end or ids!=[expected_install] or len(build)!=1 or build[0][0]!=2 or build[0][1]!=0x00100000 or len(sigs)!=1 or len(linkedit)!=1: fail('validate','load-command-policy')
    dependency=_dependency_audit(data,bridge)
    families=dependency['families']
    check_code_signature(data,sigs[0][0],sigs[0][1],expected_sign,linkedit[0])
    if sym is None: fail('validate','objc-symbols')
    symoff,nsyms,stroff,strsize=sym
    if nsyms>1000000 or symoff+nsyms*16>len(data) or stroff+strsize>len(data): fail('validate','symtab-bounds')
    classes=set()
    for i in range(nsyms):
        no,typ,sect,desc,value=struct.unpack_from('<IBBHQ',data,symoff+16*i)
        if no>=strsize or (typ&0xe0) or (typ&0x0e)!=0x0e: continue
        name=cstring(data,stroff+no,stroff+strsize)
        prefix='_OBJC_CLASS_$_'
        if name.startswith(prefix): classes.add(name[len(prefix):])
    if not classes: fail('validate','objc-class')
    allowed_prefixes=('PetDFYAddon','ZZZZZZPetDFYAddon') if bridge else ('PetDFYAddon',)
    if any(not c.startswith(allowed_prefixes) for c in classes): fail('validate','objc-class')
    if len(objc_sizes)!=1 or objc_sizes[0]!=len(classes)*8: fail('validate','objc-classlist-coverage')
    if arch=='arm64e':
        try:
            from addon_auth import audit_arm64e
            result=audit_arm64e(data,len(classes))
            if result['field_count']!=6*len(classes): fail('validate','objc-auth-coverage')
        except GateError: raise
        except Exception: fail('validate','objc-auth-fields')
    return {'classes':sorted(classes),'dependencies':sorted(set(families)-{'objc','system'})}

def inspect_binary(path, filename):
    if filename not in FILES: fail('validate','filename')
    p=pathlib.Path(path)
    if p.is_symlink() or not p.is_file(): fail('validate','binary-file')
    size=p.stat().st_size
    if size<128 or size>MAX_BINARY: fail('validate','binary-size')
    data=p.read_bytes(); parts=parse_fat(data); records=[]; common=None
    is_bridge=filename==BRIDGE
    for arch in ('arm64','arm64e'):
        m=parse_slice(parts[arch],INSTALL_IDS[filename],SIGN_IDS[filename],is_bridge,arch)
        if common is None: common=m
        elif m!=common: fail('validate','arch-metadata-mismatch')
        records.append(arch)
    return {'file':filename,'sha256':hashlib.sha256(data).hexdigest(),'size':size,
            'architectures':records,'signature_identifier':SIGN_IDS[filename],
            'install_name_status':'PASS','signature_status':'PASS',
            'dependency_families':common['dependencies'],'objc_class_count':len(common['classes']),
            'objc_auth_field_audit':'PASS'}

def build_evidence(project,rows):
    try:
        import addon_evidence
        return addon_evidence.build(project,rows)
    except Exception: fail('artifact','native-evidence-binding')

RECEIPT_KEYS={'schema_version','source_sha','components','toolchain','fixtures','evidence'}
COMPONENT_KEYS={'file','sha256','size','architectures','signature_identifier','install_name_status','signature_status','dependency_families','objc_class_count','objc_auth_field_audit'}
def canonical(obj): return (json.dumps(obj,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def validate_receipt(receipt, source_sha):
    if not isinstance(receipt,dict) or set(receipt)!=RECEIPT_KEYS or receipt.get('schema_version')!=1 or receipt.get('source_sha')!=source_sha: fail('artifact','receipt-schema')
    if receipt.get('fixtures')!=[]: fail('artifact','fixtures')
    try:
        import addon_evidence
        addon_evidence.validate(receipt.get('evidence'),receipt.get('components'))
    except Exception: fail('artifact','native-evidence-schema')
    tc=receipt.get('toolchain')
    if not isinstance(tc,dict) or set(tc)!={'clang_version','iphoneos_sdk'} or not valid_version(tc['clang_version']) or not valid_version(tc['iphoneos_sdk'],True): fail('artifact','toolchain')
    comps=receipt.get('components')
    if not isinstance(comps,list) or [c.get('file') if isinstance(c,dict) else None for c in comps]!=list(FILES): fail('artifact','components')
    for c in comps:
        if set(c)!=COMPONENT_KEYS or not re.fullmatch(r'[0-9a-f]{64}',str(c.get('sha256'))): fail('artifact','component-schema')
        if type(c.get('size')) is not int or not 128<=c['size']<=MAX_BINARY: fail('artifact','component-size')
        if c.get('architectures')!=['arm64','arm64e'] or c.get('signature_identifier')!=SIGN_IDS[c['file']]: fail('artifact','component-identity')
        if c.get('objc_auth_field_audit')!='PASS': fail('artifact','objc-auth-field-audit')
        if type(c.get('objc_class_count')) is not int or not 1<=c['objc_class_count']<=512: fail('artifact','objc-count')
        expected={'Foundation','UIKit','CoreFoundation','Preferences'}|({'Substrate'} if c['file']==BRIDGE else set())
        if not isinstance(c.get('dependency_families'),list) or set(c['dependency_families'])!=expected or len(c['dependency_families'])!=len(expected): fail('artifact','dependency-schema')

def write_exact(path,data,mode=0o600):
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0)
    try: fd=os.open(path,flags,mode)
    except Exception: fail('artifact','write')
    with os.fdopen(fd,'wb') as f: f.write(data)

def validate_artifact_dir(root, source_sha):
    root=pathlib.Path(root)
    if root.is_symlink() or not root.is_dir(): fail('artifact','directory')
    try: entries=list(root.iterdir())
    except Exception: fail('artifact','directory')
    expected=set(FILES)|{'receipt.json'}
    if {p.name for p in entries}!=expected: fail('artifact','file-set')
    if any(p.is_symlink() or not p.is_file() for p in entries): fail('artifact','file-type')
    recpath=root/'receipt.json'
    if recpath.stat().st_size>MAX_RECEIPT: fail('artifact','receipt-size')
    raw=recpath.read_bytes()
    try: receipt=json.loads(raw)
    except Exception: fail('artifact','receipt-json')
    validate_receipt(receipt,source_sha)
    if raw!=canonical(receipt): fail('artifact','receipt-canonical')
    byname={c['file']:c for c in receipt['components']}
    for name in FILES:
        p=root/name
        if p.stat().st_size>MAX_BINARY or p.stat().st_size!=byname[name]['size']: fail('artifact','binary-size')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=byname[name]['sha256']: fail('artifact','binary-hash')
        actual=inspect_binary(p,name)
        if actual!=byname[name]: fail('artifact','binary-revalidation')
    return receipt

def create_artifacts(project, runner_temp, source_sha, toolchain):
    private_out=pathlib.Path(project)/'artifacts'
    if private_out.is_symlink() or not private_out.is_dir(): fail('validate','build-output')
    rows=[inspect_binary(private_out/name,name) for name in FILES]
    receipt={'schema_version':1,'source_sha':source_sha,'components':rows,
             'toolchain':toolchain,'fixtures':[],'evidence':build_evidence(project,rows)}
    validate_receipt(receipt,source_sha)
    root=pathlib.Path(runner_temp)/ARTIFACT_DIR
    if root.exists() or root.is_symlink(): fail('artifact','staging-exists')
    root.mkdir(mode=0o700)
    for name in FILES:
        src=private_out/name
        if src.is_symlink() or not src.is_file(): fail('artifact','binary-file')
        write_exact(root/name,src.read_bytes())
    write_exact(root/'receipt.json',canonical(receipt))
    validate_artifact_dir(root,source_sha)
    return root,hashlib.sha256((root/'receipt.json').read_bytes()).hexdigest()

def remove_private(path):
    p=pathlib.Path(path)
    try:
        if p.is_symlink() or (p.exists() and not p.is_dir()): p.unlink()
        elif p.exists(): shutil.rmtree(p)
    except Exception: pass

def scrub_parent_env():
    for k in list(os.environ):
        u=k.upper()
        if any(t in u for t in ('TOKEN','SECRET','PASSWORD','API_KEY','GIT_CONFIG','ACTIONS_RUNTIME')):
            os.environ.pop(k,None)

def run_build():
    os.umask(0o077)
    stage='input'; runner_temp=None; root=None; log=None
    try:
        repo=os.environ.get('SOURCE_REPO',''); sha=os.environ.get('SOURCE_SHA',''); path=os.environ.get('SOURCE_PATH','')
        validate_inputs(repo,sha,path)
        runner_temp=os.environ.get('RUNNER_TEMP','')
        if not runner_temp: fail('input','runner-temp')
        temp=pathlib.Path(runner_temp)
        if not temp.exists() or temp.is_symlink() or not temp.is_dir(): fail('input','runner-temp')
        stage='fetch'; token=os.environ.get('GH_TOKEN','')
        root,project=fetch_private_source(repo,sha,token,runner_temp)
        token=None
        scrub_parent_env()
        stage='compile'; env=build_environment(runner_temp)
        env['PETDFY_SOURCE_SHA']=sha
        toolchain=get_toolchain()
        log=pathlib.Path(runner_temp)/'petdfy-addon-private-build.log'
        if sys.platform!='darwin': fail('compile','not-macos')
        sandbox=pathlib.Path('/usr/bin/sandbox-exec')
        if not sandbox.is_file(): fail('compile','sandbox-unavailable')
        execute_private([sys.executable,str(project/ENTRY)],project,env,log,sandbox=True)
        stage='validate'; out,receipt_hash=create_artifacts(project,runner_temp,sha,toolchain)
        try: log.unlink()
        except Exception: pass
        remove_private(root)
        remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-home')
        remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-tmp')
        print('ADDON_TEST9_BUILD_OK source_sha='+sha+' receipt_sha='+receipt_hash,flush=True)
        return 0
    except GateError as e:
        if runner_temp:
            remove_private(pathlib.Path(runner_temp)/ARTIFACT_DIR)
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-private-source')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-private-build.log')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-home')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-tmp')
        print('ADDON_TEST9_BUILD_FAILED stage='+e.stage+' category='+e.category+' line=0',file=sys.stderr,flush=True)
        return 1
    except Exception:
        if runner_temp:
            remove_private(pathlib.Path(runner_temp)/ARTIFACT_DIR)
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-private-source')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-private-build.log')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-home')
            remove_private(pathlib.Path(runner_temp)/'petdfy-addon-build-tmp')
        print('ADDON_TEST9_BUILD_FAILED stage=internal category=unexpected line=0',file=sys.stderr,flush=True)
        return 1

if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1]!='run':
        print('ADDON_TEST9_BUILD_FAILED stage=input category=command line=0',file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(run_build())
