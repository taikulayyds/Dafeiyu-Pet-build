"""Bounded lifecycle rows only, exact candidate locked; never private logs."""
import hashlib,json,pathlib
from failure_context import LOCK,read_file,inside,pairs
from addon_evidence import manifest,validate_lifecycle
PREFIX='ADDON_LIFECYCLE_CONTEXT '
def context(project,source_sha,digest):
 try:
  root=pathlib.Path(project)
  if source_sha!=LOCK['source_sha']:raise ValueError()
  for name,h in LOCK['hashes'].items():
   if hashlib.sha256(read_file(inside(root,name),4*1024*1024)).hexdigest()!=h:raise ValueError()
  if digest(root)!=LOCK['manifest_sha256']:raise ValueError()
  life=json.loads(read_file(inside(root,'artifacts/uikit-lifecycle.json'),16384),object_pairs_hook=pairs)
  validate_lifecycle(life,manifest(root))
  lines=[PREFIX+'binding=valid result='+life['interpretation']]
  for arm in life['arms']:
   rows=','.join('%d:%d:%d:%d'%(x['seq'],x['event'],x['flags'],x['appearances']) for x in arm['events'])
   lines.append(PREFIX+'arm='+arm['arm']+' terminal='+str(arm['terminal'])+' events='+rows)
  return '\n'.join(lines)
 except Exception:return PREFIX+'binding=invalid result=unavailable'
