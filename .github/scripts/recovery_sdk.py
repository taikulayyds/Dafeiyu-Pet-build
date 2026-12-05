"""Finite public SDK path/include IDs; zero arbitrary strings may leave staging."""
import json,pathlib,re
DATA=json.loads(pathlib.Path(__file__).with_name('recovery-sdk-enum.json').read_text())
HEADERS={name:i for i,name in enumerate(DATA['headers'],1)}
INCLUDES={name:i for i,name in enumerate(DATA['includes'],1)}
RX=re.compile(r'/Applications/[^\r\n]+/iPhoneSimulator[0-9.]*\.sdk/([^\r\n]+):([0-9]{1,5}):([0-9]{1,5}): (?:fatal )?error: (.{1,4096})')
def details(text):
 rows=[]
 for line in text.splitlines():
  m=RX.fullmatch(line)
  if not m or not 1<=int(m[2])<=65535 or not 1<=int(m[3])<=10000:continue
  message=m[4];missing=re.fullmatch(r"'([^'\r\n]+)' file not found",message)
  row={'header':HEADERS.get(m[1],0),'line':int(m[2]),'include':INCLUDES.get(missing[1],0) if missing else 0,'missing':bool(missing)}
  if row not in rows:rows.append(row)
  if len(rows)==4:break
 return rows

def missing_subframework(text,sdk):
 for line in text.splitlines():
  m=RX.fullmatch(line)
  if not m:continue
  missing=re.fullmatch(r"'([A-Za-z0-9_]+/[A-Za-z0-9_./-]+\.h)' file not found",m[4])
  if not missing or missing[1] not in INCLUDES:continue
  module,header=missing[1].split('/',1)
  if '..' in header.split('/'):continue
  path=pathlib.Path(sdk)/'System/Library/SubFrameworks'/(module+'.framework')/'Headers'/header
  if path.is_file():return pathlib.Path(sdk)/'System/Library/SubFrameworks'
 return None
