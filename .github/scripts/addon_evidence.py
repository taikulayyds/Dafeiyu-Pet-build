"""Strict bounded transport of same-run native evidence. Never exports raw logs."""
import hashlib,json,pathlib,re
SCRIPTS=('build_preferences_macos.py','run_native_gui.py','validate_preferences.py','component_contract.py','vendor/metadata_audit.py','vendor/signature_primitives.py')
FIXTURE_KEYS={'schema_version','platform','framework','status','source_manifest_sha256','harness_sha256','cases','simulator_runtime','simulator_arch'}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def manifest(project):
 project=pathlib.Path(project);paths=[p for p in (project/'preferences').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
 paths += [project/'scripts'/n for n in SCRIPTS]
 if any(p.is_symlink() for p in paths):raise ValueError('source-link')
 return {p.relative_to(project).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}
def normalize_audit(audit,filename):
 obj=json.loads(json.dumps(audit));obj['metadata']['path']=filename;return obj
def validate(evidence,component_rows):
 if not isinstance(evidence,dict) or set(evidence)!={'source_manifest','apple_build','audits','uikit_fixture'}:raise ValueError('evidence-schema')
 m=evidence['source_manifest']
 if not isinstance(m,dict) or not 1<=len(m)<=200:raise ValueError('source-count')
 allowed={'scripts/'+n for n in SCRIPTS}
 for p,h in m.items():
  if not isinstance(p,str) or p.startswith('/') or '\\' in p or any(x in ('','.','..') for x in p.split('/')) or any(ord(x)<32 for x in p):raise ValueError('source-path')
  if not (p.startswith('preferences/') or p in allowed) or not isinstance(h,str) or not re.fullmatch('[0-9a-f]{64}',h):raise ValueError('source-manifest')
 if not allowed<=m.keys() or 'preferences/tests/native_gui/main.m' not in m:raise ValueError('required-sources')
 if evidence['apple_build']!={'platform':'Darwin','architectures':['arm64','arm64e']}:raise ValueError('apple-build')
 f=evidence['uikit_fixture']
 if not isinstance(f,dict) or set(f)!=FIXTURE_KEYS:raise ValueError('fixture-schema')
 if (f['schema_version'],f['platform'],f['framework'],f['status'],f['simulator_arch'])!=(1,'iOS Simulator','UIKit','PASS','arm64'):raise ValueError('fixture-status')
 if type(f['cases']) is not int or f['cases']!=10 or f['source_manifest_sha256']!=digest(m) or f['harness_sha256']!=m['preferences/tests/native_gui/main.m']:raise ValueError('fixture-binding')
 if not isinstance(f['simulator_runtime'],str) or not re.fullmatch(r'[0-9]{1,2}(?:\.[0-9]{1,2}){1,2}',f['simulator_runtime']):raise ValueError('runtime')
 audits=evidence['audits']
 if not isinstance(audits,dict) or set(audits)!={'prefs','bridge'}:raise ValueError('audits')
 for name,row in zip(('prefs','bridge'),component_rows):
  a=audits[name]
  if not isinstance(a,dict) or set(a)!={'sha256','normalized_receipt_sha256'} or a['sha256']!=row['sha256'] or not re.fullmatch('[0-9a-f]{64}',str(a['normalized_receipt_sha256'])):raise ValueError('audit-binding')
 return evidence

def build(project,component_rows):
 project=pathlib.Path(project);out=project/'artifacts';m=manifest(project)
 b=json.loads((out/'build-receipt.json').read_text());f=json.loads((out/'uikit-fixture.json').read_text())
 if b['source_manifest']!=m or b['uikit_fixture']!=f or json.loads((out/'source-manifest.json').read_text())!=m:raise ValueError('stale-build')
 audits={}
 for name,row in zip(('prefs','bridge'),component_rows):
  a=json.loads((out/(name+'-validation.json')).read_text())
  if a!=b['components'][name] or a['pass'] is not True or a['sha256']!=row['sha256'] or a['metadata']['pass'] is not True:raise ValueError('private-audit-binding')
  audits[name]={'sha256':row['sha256'],'normalized_receipt_sha256':digest(normalize_audit(a,row['file']))}
 e={'source_manifest':m,'apple_build':{'platform':b['platform'],'architectures':b['architectures']},'audits':audits,'uikit_fixture':f}
 return validate(e,component_rows)
