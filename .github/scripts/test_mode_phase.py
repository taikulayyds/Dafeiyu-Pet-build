import copy,hashlib,json,pathlib,tempfile,unittest
from unittest.mock import patch
import mode_phase as m
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name);self.p=self.root/'artifacts/mode-phase.json';self.p.parent.mkdir();self.file=self.root/'approved.py';self.file.write_text('synthetic-approved');self.lock={'approved.py':hashlib.sha256(self.file.read_bytes()).hexdigest()};self.row={'schema_version':1,'phase':'compile','status':'RUNNING','source_sha':'a'*40,'source_manifest_sha256':'b'*64};self.write();self.patch=patch.object(m,'LOCK',self.lock);self.patch.start();self.addCleanup(self.patch.stop)
 def write(self,row=None):self.p.write_text(json.dumps(self.row if row is None else row))
 def get(self):return m.classify(self.root,'a'*40,lambda p:'b'*64)
 def test_all_fixed_phases(self):
  for phase in m.PHASES:
   self.row['phase']=phase;self.write();self.assertEqual(self.get(),'native-mode-'+phase+'-failed')
 def test_nonfailure_does_not_mask_later_gates(self):
  for status in ('PASS','SKIP'):
   self.row['status']=status;self.write();self.assertIsNone(self.get())
 def test_missing(self):self.p.unlink();self.assertIsNone(self.get())
 def test_malformed(self):self.p.write_text('{');self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_duplicate(self):self.p.write_text(json.dumps(self.row)[:-1]+',"phase":"boot"}');self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_symlink(self):self.p.unlink();self.p.symlink_to(self.file);self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_oversize(self):self.p.write_text('x'*1025);self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_stale_source(self):self.row['source_sha']='c'*40;self.write();self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_stale_manifest(self):self.row['source_manifest_sha256']='c'*64;self.write();self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_unapproved_runner(self):self.file.write_text('modified');self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_strict_types_and_no_arbitrary_output(self):
  for k,v in [('schema_version',True),('phase','private-secret'),('status','private-secret'),('phase',[]),('source_manifest_sha256',42)]:
   row=copy.deepcopy(self.row);row[k]=v;self.write(row);self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
 def test_extra_field(self):row=dict(self.row,extra='private-secret');self.write(row);self.assertEqual(self.get(),'native-mode-diagnostic-invalid')
if __name__=='__main__':unittest.main()
