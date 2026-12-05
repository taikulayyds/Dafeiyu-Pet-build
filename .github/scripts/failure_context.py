"""Supplemental fixed context; never changes gate decisions or emits raw text."""
import hashlib,json,os,pathlib,re,stat
LOCK=json.loads(pathlib.Path(__file__).with_name('failure-context-lock.json').read_text())
PHASES=('sdk','runtime-list','link-interface','device-types','compile','sign','create','boot','install','launch','native-result')
ERRORS=('CalledProcessError','TimeoutExpired','JSONDecodeError','AssertionError','OSError','RuntimeError','ValueError','KeyError','ResultRejected','FileNotFoundError','PermissionError','UnicodeDecodeError','TypeError','SystemExit')
PREFIX='ADDON_FAILURE_CONTEXT '
MAX_LOG=4*1024*1024

def pairs(items):
 obj={}
 for k,v in items:
  if k in obj:raise ValueError()
  obj[k]=v
 return obj

def read_file(path,limit):
 fd=os.open(path,os.O_RDONLY|getattr(os,'O_NOFOLLOW',0)|os.O_NONBLOCK)
 with os.fdopen(fd,'rb') as f:
  st=os.fstat(f.fileno())
  if not stat.S_ISREG(st.st_mode) or not 0<=st.st_size<=limit:raise ValueError()
  data=f.read(limit+1)
 if len(data)!=st.st_size or len(data)>limit or b'\0' in data:raise ValueError()
 return data

def inside(root,name):
 p=root
 for part in pathlib.PurePosixPath(name).parts:
  if part in ('','..','.'):raise ValueError()
  p=p/part
  if p.is_symlink():raise ValueError()
 return p

def trace_frames(root,text):
 paths={str(root/cfg['path']):int(i) for i,cfg in LOCK['files'].items()}
 rows=[];block=None
 def finish(kind):
  if block:
   for ident,frames in sorted(block.items()):
    caller=next((x for x in reversed(frames) if x[1] not in ('run','sim','probe_phase','skip')),frames[-1])
    n=caller[0];phase=LOCK['files'][str(ident)]['lines'][str(n)]
    row=f'f{ident}-n{n}-p{phase}-e{kind}'
    if row not in rows:rows.append(row)
 for line in text.splitlines():
  if line=='Traceback (most recent call last):':
   finish(0);block={};continue
  if block is None:continue
  m=re.fullmatch(r'  File "([^"\r\n]+)", line ([0-9]{1,4}), in ([A-Za-z_][A-Za-z_0-9]*|<module>)',line)
  if m:
   ident=paths.get(m[1]);number=int(m[2])
   if ident and str(number) in LOCK['files'][str(ident)]['lines']:block.setdefault(ident,[]).append((number,m[3]))
   continue
  e=re.fullmatch(r'(?:(?:subprocess|json\.decoder)\.)?([A-Za-z_][A-Za-z_0-9]*)(?::[^\r\n]*)?',line)
  if e:
   kind=ERRORS.index(e[1])+1 if e[1] in ERRORS else 0
   finish(kind);block=None
 finish(0)
 return ','.join(rows[-6:]) if rows else 'none'

def context(project,source_sha,digest,log_path):
 root=pathlib.Path(project);base='binding=invalid mode=unread phase=none log=unread frames=none'
 try:
  if type(source_sha) is not str or source_sha!=LOCK['source_sha'] or any(c in str(root) for c in '\r\n\0'):return PREFIX+base
  for n,h in LOCK['hashes'].items():
   if hashlib.sha256(read_file(inside(root,n),MAX_LOG)).hexdigest()!=h:return PREFIX+base
  if digest(root)!=LOCK['manifest_sha256']:return PREFIX+base
 except Exception:return PREFIX+base
 mode='invalid';phase='none'
 try:
  p=inside(root,'artifacts/mode-phase.json')
  try:data=read_file(p,1024)
  except FileNotFoundError:mode='absent'
  else:
   row=json.loads(data,object_pairs_hook=pairs)
   keys={'schema_version','phase','status','source_sha','source_manifest_sha256'}
   if type(row) is not dict or set(row)!=keys or type(row['schema_version']) is not int or row['schema_version']!=1:raise ValueError()
   if type(row['phase']) is not str or row['phase'] not in PHASES or type(row['status']) is not str or row['status'] not in ('RUNNING','PASS','SKIP'):raise ValueError()
   if row['source_sha']!=source_sha or row['source_manifest_sha256']!=LOCK['manifest_sha256']:raise ValueError()
   mode=row['status'].lower();phase=row['phase']
 except Exception:mode='invalid';phase='none'
 log='invalid';frames='none'
 try:
  text=read_file(pathlib.Path(log_path),MAX_LOG).decode('utf-8',errors='strict')
  frames=trace_frames(root,text);log='valid'
 except Exception:pass
 return PREFIX+f'binding=valid mode={mode} phase={phase} log={log} frames={frames}'
