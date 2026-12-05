"""Fixed-hash, fixed-enum diagnostics only; never emits a private log line."""
import hashlib,json,pathlib,re
PHASES={'sdk','runtime-list','link-interface','device-types','compile','sign','create','boot','install','launch','native-result'}
LOCK=json.loads(pathlib.Path(__file__).with_name('mode-phase-lock.json').read_text())
def pairs(items):
 d={}
 for k,v in items:
  if k in d:raise ValueError('duplicate')
  d[k]=v
 return d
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
  return 'native-mode-'+phase+'-failed'
 except Exception:return 'native-mode-diagnostic-invalid'
