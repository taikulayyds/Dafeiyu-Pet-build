"""Fixed-hash, fixed-enum diagnostics only; never emits a private log line."""
import hashlib,json,os,pathlib,re,stat
PHASES={'sdk','runtime-list','link-interface','device-types','compile','sign','create','boot','install','launch','native-result'}
LOCK=json.loads(pathlib.Path(__file__).with_name('mode-phase-lock.json').read_text())
MAX_NATIVE_RESULT_LOG=4*1024*1024
_NATIVE_EXCEPTION="PetDFYAddonModeTestFailure"
# SHA-256 bindings keep exact LOCK-reviewed messages out of source and diagnostics.
_REQUIRE_HASHES={
 'b5440119fcc78f1a8574f67272a5539a0cde4572bbce82c7a1b5e0e28420d2a1':'01',
 '122e3858724255496cdf7c68a56ffe940d2fb08cccc6bc3afd16cbe9c7f22d79':'02',
 '1730d6179dbead370e9814aceb58ce015c13df93abea02373d00be110e077c2b':'03',
 '461f379f71fc5fe97c6e0d6ffc1bddf261248428f560b0d2142af94c91119cea':'04',
 '1d91897fc8cb7ce698b48f14471d8db916b719e18f36c315be73f5cd5cec0202':'05',
 '2a85d1273e7024259f1197c62cd1d730620dd68f4212cb78d6859822cc3c5442':'06',
 '8f63466ccd36e596512c51c4e52a3db808348550f21e5a428a10de627c9aec31':'07',
 'e78472fc3cfca7b41b1f071d4333fda8509dc0bd3e6e137fd24630f569e5d58e':'08',
 'dacb12bf4f77004a02f64ba176bd3659bafdfc891728160f4badf4d8315a68c2':'09',
 '7454c6d420f66cd0e27d684923e91e612e68dc224a535e4275db031b270cc630':'10',
 '7d485038dc1a083402ea0232b030fe6383cb2a9ed4ba1ac6d773abe81981e13b':'11',
 'b62157bd2eeaa8ca47054750eb31fc4736e9f2fe453f8fe058a015059e8953cb':'12',
 '8577955bad3b6d2ed8196cf1761a6cce873c0403b94a05b4d2a076a4fe19b7ef':'13',
 '9bc60d3084b86386d55af335119e791c7e37502e8fa3fcf6e4567eb57d2c3557':'14',
 'd0c09c70ab0fc4dc944396c1fb6e5bbccb72f28dcd644afe0e68a7011e635cf1':'15',
}

def _native_message_hash(message):
 return hashlib.sha256(message.encode('utf-8')).hexdigest()
_NATIVE_FAILURE='FAIL | The native mode fixture did not complete successfully'
_NATIVE_PASS='PASS: native Preferences mode construction and selector round-trip'
_EXCEPTION_LINE=re.compile(r"(?:\*\*\* )?Terminating app due to uncaught exception '([^'\r\n]{1,80})', reason: '([^'\r\n]{1,512})'")
_SIMCTL_ERROR_LINE=re.compile(r'An error was encountered processing the command \(domain=FBSOpenApplicationServiceErrorDomain, code=-?[0-9]{1,5}\): [^\r\n]{1,512}')
def pairs(items):
 d={}
 for k,v in items:
  if k in d:raise ValueError('duplicate')
  d[k]=v
 return d

def _read_native_log(path):
 """Read only a small, stable regular file without following links or blocking."""
 if path is None:return None
 nofollow=getattr(os,'O_NOFOLLOW',None); nonblock=getattr(os,'O_NONBLOCK',None)
 if nofollow is None or nonblock is None:return None
 fd=None
 try:
  fd=os.open(path,os.O_RDONLY|nofollow|nonblock)
  before=os.fstat(fd)
  if not stat.S_ISREG(before.st_mode) or not 0<before.st_size<=MAX_NATIVE_RESULT_LOG:return None
  chunks=[];total=0
  while total<=MAX_NATIVE_RESULT_LOG:
   chunk=os.read(fd,min(65536,MAX_NATIVE_RESULT_LOG+1-total))
   if not chunk:break
   chunks.append(chunk);total+=len(chunk)
  after=os.fstat(fd)
  if total>MAX_NATIVE_RESULT_LOG or total!=before.st_size or after.st_size!=before.st_size:return None
  if (before.st_dev,before.st_ino,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_mtime_ns,after.st_ctime_ns):return None
  raw=b''.join(chunks)
  if b'\x00' in raw:return None
  text=raw.decode('utf-8',errors='strict')
  if any(ord(c)<32 and c not in '\t\r\n' for c in text):return None
  lines=text.splitlines()
  if any(len(line)>8192 for line in lines):return None
  return lines
 except Exception:return None
 finally:
  if fd is not None:
   try:os.close(fd)
   except Exception:pass

def _classify_native_result(log_path):
 if log_path is None:return 'native-mode-native-result-failed'
 lines=_read_native_log(log_path)
 if lines is None:return 'native-mode-native-result-unknown'
 fail_count=lines.count(_NATIVE_FAILURE)
 if fail_count>1:return 'native-mode-native-result-unknown'
 if fail_count==0:return 'native-mode-native-result-failed'
 if any(_NATIVE_PASS in line for line in lines):return 'native-mode-native-result-unknown'
 matches=[]
 for line in lines:
  m=_EXCEPTION_LINE.fullmatch(line)
  site=_REQUIRE_HASHES.get(_native_message_hash(m.group(2))) if m else None
  if m and m.group(1)==_NATIVE_EXCEPTION and site is not None:
   matches.append('native-mode-native-result-assertion-'+site)
  elif _SIMCTL_ERROR_LINE.fullmatch(line):
   matches.append('native-mode-native-result-simctl-launch-error')
 if len(matches)>1:return 'native-mode-native-result-unknown'
 if len(matches)==1:return matches[0]
 # The trusted runner's generic failure line proves the predicate failed, not why.
 return 'native-mode-native-result-unknown'

def classify(project,source_sha,digest,log_path=None):
 root=pathlib.Path(project);p=root/'artifacts/mode-phase.json'
 if not p.exists() and not p.is_symlink():return None
 try:
  if not isinstance(source_sha,str) or re.fullmatch('[0-9a-f]{40}',source_sha) is None:return 'native-mode-diagnostic-invalid'
  if p.is_symlink() or not p.is_file() or p.stat().st_size>1024:return 'native-mode-diagnostic-invalid'
  for n,h in LOCK.items():
   q=root/n
   if q.is_symlink() or not q.is_file() or hashlib.sha256(q.read_bytes()).hexdigest()!=h:return 'native-mode-diagnostic-invalid'
  row=json.loads(p.read_bytes(),object_pairs_hook=pairs)
  if type(row) is not dict or set(row)!={'schema_version','phase','status','source_sha','source_manifest_sha256'}:return 'native-mode-diagnostic-invalid'
  if type(row['schema_version']) is not int or row['schema_version']!=1:return 'native-mode-diagnostic-invalid'
  phase=row['phase'];status=row['status']
  if type(phase) is not str or phase not in PHASES or type(status) is not str or status not in ('RUNNING','PASS','SKIP'):return 'native-mode-diagnostic-invalid'
  if row['source_sha']!=source_sha or type(row['source_manifest_sha256']) is not str or re.fullmatch('[0-9a-f]{64}',row['source_manifest_sha256']) is None or row['source_manifest_sha256']!=digest(root):return 'native-mode-diagnostic-invalid'
  if status in ('PASS','SKIP'):return None
  if phase=='compile' and log_path is not None:
   from mode_compile import FILES, classify_log
   if not set(FILES).issubset(LOCK):return 'native-mode-diagnostic-invalid'
   return classify_log(root,log_path)
  if phase=='native-result':return _classify_native_result(log_path)
  return 'native-mode-'+phase+'-failed'
 except Exception:return 'native-mode-diagnostic-invalid'
