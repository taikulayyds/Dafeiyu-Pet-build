"""Generic read-only ObjC authenticated chained-pointer schema auditor.
Independent format implementation using Apple's public fixup-chains.h layout.
No private business names, source, runtime execution or binary modification.
"""
import struct

def audit_arm64e(data, expected_classes):
 def get(fmt,off):
  n=struct.calcsize(fmt)
  if off<0 or off+n>len(data):raise ValueError('bounds')
  return struct.unpack_from(fmt,data,off)
 def u(off):return get('<I',off)[0]
 def q(off):return get('<Q',off)[0]
 def h(off):return get('<H',off)[0]
 if get('<III',0)!=(0xfeedfacf,0x100000c,0x80000002):raise ValueError('ABI')
 end=32+u(20);pos=32;segments=[];classlist=[];fix=[]
 for _ in range(u(16)):
  cmd,size=get('<II',pos)
  if size<8 or pos+size>end:raise ValueError('command')
  if cmd==0x19:
   if size<72 or 72+80*u(pos+64)>size:raise ValueError('segment')
   name=data[pos+8:pos+24].split(b'\0')[0]
   vm,vmsz,off,fsz=get('<QQQQ',pos+24)
   if off+fsz>len(data):raise ValueError('segment-range')
   segments.append((name,vm,vmsz,off,fsz))
   for j in range(u(pos+64)):
    s=pos+72+j*80
    if data[s:s+16].split(b'\0')[0]==b'__objc_classlist':classlist.append((q(s+32),q(s+40)))
  if cmd==0x80000034:
   off,sz=get('<II',pos+8)
   if off+sz>len(data) or sz<28:raise ValueError('fixups')
   fix.append((off,sz))
  pos+=size
 if pos!=end or len(fix)!=1 or len(classlist)!=1:raise ValueError('coverage')
 texts=[s for s in segments if s[0]==b'__TEXT']
 if len(texts)!=1:raise ValueError('base')
 base=texts[0][1];f,fs=fix[0];starts=f+u(f+4)
 if u(f)!=0 or not f<=starts<f+fs or u(starts)!=len(segments):raise ValueError('starts')
 chains={}
 for i,(_,vm,vmsz,off,fsz) in enumerate(segments):
  rel=u(starts+4+4*i)
  if rel==0:continue
  ss=starts+rel;ssize=u(ss);page=h(ss+4);kind=h(ss+6);segment_off=q(ss+8);count=h(ss+20)
  if not f<=ss or ss+ssize>f+fs or ssize<22+2*count or kind not in (1,7,9,12) or page not in (4096,16384) or segment_off!=vm-base:raise ValueError('chain-layout')
  if count*page>vmsz+page:raise ValueError('page-count')
  for pg in range(count):
   start=h(ss+22+2*pg)
   if start==0xffff:continue
   if start&0x8000 or start>=page:raise ValueError('multi-start-unsupported')
   slot=off+pg*page+start;visited=set();limit=min(off+fsz,off+(pg+1)*page)
   while True:
    if slot in visited or slot<off+pg*page or slot+8>limit:raise ValueError('chain-range')
    visited.add(slot);raw=q(slot);va=vm+slot-off
    if va in chains:raise ValueError('duplicate-chain')
    auth=raw>>63;bind=(raw>>62)&1;stride=(raw>>51)&2047
    target=None
    if not bind:
     target=(raw&0xffffffff)+base if auth else (raw&((1<<43)-1))|(((raw>>43)&255)<<56)
     if not auth and kind in (7,9,12):target+=base
    chains[va]=(auth,bind,(raw>>49)&3,(raw>>48)&1,(raw>>32)&65535,target)
    if not stride:break
    slot+=stride*8
 va,size=classlist[0]
 if size!=expected_classes*8 or not 0<expected_classes<=512:raise ValueError('class-count')
 roots=[]
 for i in range(expected_classes):
  ref=chains.get(va+i*8)
  if ref is None or ref[1] or ref[5] is None:raise ValueError('class-reference')
  roots.append(ref[5])
 if len(set(roots))!=len(roots):raise ValueError('duplicate-class')
 metas=[]
 def check(obj):
  for delta,div in ((0,0x6ae1),(8,0xb5ab),(32,0x61f8)):
   r=chains.get(obj+delta)
   if r is None or (r[0],r[2],r[3],r[4])!=(1,2,1,div):raise ValueError('auth-schema')
 for obj in roots:
  check(obj);isa=chains[obj]
  if isa[1] or isa[5] is None:raise ValueError('isa-target')
  metas.append(isa[5])
 if len(set(metas))!=expected_classes or set(metas)&set(roots):raise ValueError('metaclass-coverage')
 for obj in metas:check(obj)
 return {'class_count':len(roots),'metaclass_count':len(metas),'field_count':6*len(roots)}
