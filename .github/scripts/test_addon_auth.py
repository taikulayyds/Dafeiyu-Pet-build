"""Public, fully synthetic chained-ObjC positive and rejection fixtures."""
import struct,unittest
from addon_auth import audit_arm64e

def sample():
 b=bytearray(0x844);cmds=[]
 def segment(name,va,off,size,sections=()):
  c=bytearray(72+80*len(sections));struct.pack_into('<II',c,0,0x19,len(c));c[8:8+len(name)]=name.encode();struct.pack_into('<QQQQIIII',c,24,va,0x1000,off,size,7,3,len(sections),0)
  for j,(sn,sv,ss,so) in enumerate(sections):
   p=72+80*j;c[p:p+len(sn)]=sn.encode();c[p+16:p+16+len(name)]=name.encode();struct.pack_into('<QQI',c,p+32,sv,ss,so)
  return c
 cmds=[segment('__TEXT',0,0,0x400),segment('__DATA',0x1000,0x400,0x400,[('__objc_classlist',0x1000,8,0x400)]),segment('__LINKEDIT',0x2000,0x800,68),struct.pack('<IIII',0x80000034,16,0x800,68)]
 struct.pack_into('<IIIIIIII',b,0,0xfeedfacf,0x100000c,0x80000002,6,len(cmds),sum(map(len,cmds)),0,0);p=32
 for c in cmds:b[p:p+len(c)]=c;p+=len(c)
 def ptr(target,div,nxt,bind=0):return (1<<63)|(bind<<62)|(nxt<<51)|(2<<49)|(1<<48)|(div<<32)|target
 struct.pack_into('<Q',b,0x400,0x1080|(16<<51))
 entries=[(0x480,ptr(0x10c0,0x6ae1,1)),(0x488,ptr(0,0xb5ab,3,1)),(0x4a0,ptr(0x1100,0x61f8,4)),(0x4c0,ptr(0,0x6ae1,1,1)),(0x4c8,ptr(0,0xb5ab,3,1)),(0x4e0,ptr(0x1140,0x61f8,0))]
 for off,v in entries:struct.pack_into('<Q',b,off,v)
 struct.pack_into('<7I',b,0x800,0,28,0,0,0,0,0);struct.pack_into('<4I',b,0x81c,3,0,16,0)
 struct.pack_into('<IHHQIHH',b,0x82c,24,4096,12,0x1000,0,1,0)
 return bytes(b),[x[0] for x in entries]
class AuthTests(unittest.TestCase):
 def test_full_class_metaclass_six_field_coverage(self):
  b,_=sample();self.assertEqual(audit_arm64e(b,1),{'class_count':1,'metaclass_count':1,'field_count':6})
 def test_each_schema_field_rejects_auth_key_addrdiv_and_diversity_mutation(self):
  b,offsets=sample()
  for off in offsets:
   for bit in (63,49,48,32):
    with self.subTest(offset=off,bit=bit):
     bad=bytearray(b);v=struct.unpack_from('<Q',bad,off)[0]^(1<<bit);struct.pack_into('<Q',bad,off,v)
     with self.assertRaises(ValueError):audit_arm64e(bad,1)
 def test_missing_chain_and_coverage_rejected(self):
  b,_=sample()
  with self.assertRaises(ValueError):audit_arm64e(b,2)
  bad=bytearray(b);struct.pack_into('<Q',bad,0x400,0x1ff0|(16<<51))
  with self.assertRaises(ValueError):audit_arm64e(bad,1)
class EvidenceTests(unittest.TestCase):
 def test_native_evidence_rejects_tampering_and_raw_diagnostics(self):
  import copy,addon_evidence
  from test_addon_channel import synthetic_evidence
  rows=[{'sha256':'a'*64},{'sha256':'b'*64}];original=synthetic_evidence(rows)
  addon_evidence.validate(original,rows)
  for mutation in ('status','hash','raw','script','platform','count','lifecycle-status','lifecycle-hash','lifecycle-extra','lifecycle-terminal','lifecycle-overflow','lifecycle-event'):
   bad=copy.deepcopy(original)
   if mutation=='status':bad['uikit_fixture']['status']='SKIP'
   elif mutation=='hash':bad['uikit_fixture']['source_manifest_sha256']='0'*64
   elif mutation=='raw':bad['uikit_fixture']['log']='synthetic secret'
   elif mutation=='script':del bad['source_manifest']['scripts/run_native_gui.py']
   elif mutation=='platform':bad['apple_build']['platform']='Linux'
   elif mutation=='count':bad['uikit_fixture']['cases']=True
   elif mutation=='lifecycle-status':bad['uikit_lifecycle']['status']='SKIP'
   elif mutation=='lifecycle-hash':bad['uikit_lifecycle']['source_manifest_sha256']='0'*64
   elif mutation=='lifecycle-extra':bad['uikit_lifecycle']['private_log']='synthetic secret'
   elif mutation=='lifecycle-terminal':bad['uikit_lifecycle']['arms'][0]['terminal']=True
   elif mutation=='lifecycle-overflow':bad['uikit_lifecycle']['arms'][1]['overflow']=True
   else:bad['uikit_lifecycle']['arms'][0]['events'][0]['event']=999
   with self.subTest(mutation=mutation),self.assertRaises(ValueError):addon_evidence.validate(bad,rows)
if __name__=='__main__':unittest.main(verbosity=2)
