#!/usr/bin/env python3
"""Fail-closed public log boundary. Never print private diagnostics or exceptions."""
import base64,gzip,hashlib,io,json,os,pathlib,re,sys
AS='Library/MobileSubstrate/DynamicLibraries/DafeiyuPetAssets/'
NOTICE='layout/usr/share/doc/com.minis.dafeiyupet/THIRD-PARTY-NOTICES.md'
FILES={'scripts/basic_webp_package_manifest.json','scripts/package_resources_manifest.json','scripts/license_manifest.json',NOTICE,'layout/'+AS+'basic-webp.plist','layout/'+AS+'basic-webp-catalog.json','layout/Library/PreferenceLoader/Preferences/com.minis.dafeiyupet.prefs.plist','docs/settings-hero-hd.json'}
def sha(b):return hashlib.sha256(b).hexdigest()
def check(ok):
 if not ok:raise ValueError('boundary rejected')
def clean(line):
 # Only recognized logger prefixes, never arbitrary substring matching.
 line=re.sub(r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d+Z ','',line)
 return re.sub(r'^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+ (?:roam|fixture)\[\d+:\d+\] ','',line)
def validated_output(log,root,scheme,source,run,attempt,markers):
 check(log.stat().st_size<=128*1024*1024)
 lines=log.read_text(errors='replace').splitlines();found=set();blocks=[];current=None
 for raw in lines:
  line=clean(raw)
  if line in markers:found.add(line)
  if line.startswith('DFY_DELIVERY_EVIDENCE_BEGIN'):
   check(current is None);m=re.fullmatch(r'DFY_DELIVERY_EVIDENCE_BEGIN v1 (rootless|roothide) ([0-9a-f]{64}) ([0-9]+)',line);check(m is not None);current=[m,[],[line]]
  elif line.startswith('DFY_EVIDENCE_DATA'):
   check(current is not None);m=re.fullmatch(r'DFY_EVIDENCE_DATA ([A-Za-z0-9+/=]{1,160})',line);check(m is not None);current[1].append(m[1]);current[2].append(line);check(sum(map(len,current[1]))<=350000)
  elif line.startswith('DFY_DELIVERY_EVIDENCE_END'):
   check(current is not None);check(line=='DFY_DELIVERY_EVIDENCE_END v1 '+current[0][1]+' '+current[0][2]);current[2].append(line);blocks.append(current);current=None
 check(current is None and len(blocks)==1);check(found==set(markers))
 m,chunks,block=blocks[0];check(m[1]==scheme and int(m[3])<=256*1024)
 zipped=base64.b64decode(''.join(chunks),validate=True);check(len(zipped)==int(m[3]) and sha(zipped)==m[2])
 with gzip.GzipFile(fileobj=io.BytesIO(zipped)) as f:raw=f.read(2*1024*1024+1)
 check(len(raw)<=2*1024*1024);e=json.loads(raw)
 # Match the exact emitter serialization: reject duplicate-key hidden fields,
 # extra gzip members/comments, alternate headers and noncanonical base64.
 check(raw==json.dumps(e,sort_keys=True,separators=(',', ':'),ensure_ascii=False).encode())
 check(zipped==gzip.compress(raw,compresslevel=9,mtime=0))
 check(base64.b64encode(zipped).decode()==''.join(chunks))
 check(set(e)=={'schema','sourceSHA','scheme','runID','runAttempt','emissionPoint','files','packages'})
 check(e['schema']==1 and e['sourceSHA']==source and e['scheme']==scheme and str(e['runID'])==run and str(e['runAttempt'])==attempt)
 check(e['emissionPoint']=='after-build.sh-final-native-package-gates' and set(e['files'])==FILES)
 for name,record in e['files'].items():
  check(set(record)=={'bytes','sha256','text'});p=root/name
  if name==NOTICE and not p.is_file():
   candidates=[root/'.theos/_'/name[7:],root/'.theos/_/var/jb'/name[7:]];present=[p for p in candidates if p.is_file()];check(len(present)==1);p=present[0]
  check(p.is_file() and not p.is_symlink());b=p.read_bytes();check(len(b)==record['bytes'] and sha(b)==record['sha256'] and b==record['text'].encode())
 pkgs=sorted((root/'packages').glob('*.deb'));check(len(pkgs)==1 and len(e['packages'])==1)
 p=pkgs[0];check(p.is_file() and not p.is_symlink());b=p.read_bytes();record=e['packages'][0]
 check(record=={'name':p.name,'bytes':len(b),'sha256':sha(b)})
 # Output only the exact reviewed finite messages and original evidence framing/data.
 return '\n'.join(sorted(found)+block)+'\n'
def main():
 try:
  log,root,scheme,source,run,attempt=sys.argv[1:]
  markers=json.loads((pathlib.Path(__file__).parent/'public_markers.json').read_text())
  output=validated_output(pathlib.Path(log),pathlib.Path(root),scheme,source,run,attempt,markers)
 except Exception:
  print('DFY_PUBLIC_BOUNDARY_FAILED code=1',file=sys.stderr);return 1
 sys.stdout.write(output);return 0
if __name__=='__main__':sys.exit(main())
