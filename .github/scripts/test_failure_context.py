import unittest,tempfile,pathlib,json,shutil,hashlib,os,subprocess,sys
from unittest.mock import patch
import failure_context as f
# No source fetch: all nine protected paths use synthetic bytes/hashes in tests.
# Runtime configuration retains the actual reviewed fixed source/hash binding.
class ContextTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name);self.log=self.root/'private.log';self.log.write_text('')
  self.lock=json.loads(json.dumps(f.LOCK));self.lock['hashes']={}
  for name in f.LOCK['hashes']:
   p=self.root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('reviewed-fixture\n');self.lock['hashes'][name]=hashlib.sha256(p.read_bytes()).hexdigest()
  self.patch=patch.object(f,'LOCK',self.lock);self.patch.start();self.addCleanup(self.patch.stop)
  (self.root/'artifacts').mkdir();self.mode=self.root/'artifacts/mode-phase.json'
 def get(self,sha=None,digest=None):return f.context(self.root,sha or self.lock['source_sha'],digest or (lambda p:self.lock['manifest_sha256']),self.log)
 def row(self,status='PASS',phase='native-result'):
  x={'schema_version':1,'phase':phase,'status':status,'source_sha':self.lock['source_sha'],'source_manifest_sha256':self.lock['manifest_sha256']};self.mode.write_text(json.dumps(x));return x
 def trace(self,ident,n,error='RuntimeError',helper=None):
  path=self.root/self.lock['files'][str(ident)]['path'];s=f'Traceback (most recent call last):\n  File "{path}", line {n}, in main\n'
  if helper:s+=f'  File "{path}", line {helper}, in run\n'
  return s+error+': PRIVATE_TOKEN argv /secret/path\n'
 def test_pass_then_gui_command(self):
  self.row();self.log.write_text(self.trace(2,98,helper=86));r=self.get();self.assertIn('mode=pass phase=native-result',r);self.assertIn('f2-n98-p6-e6',r)
 def test_skip_then_gui_command(self):
  self.row('SKIP','launch');self.log.write_text(self.trace(2,105,helper=86));self.assertIn('mode=skip phase=launch',self.get());self.assertIn('f2-n105-p10-e6',self.get())
 def test_absent_with_build_prechecks(self):
  for n in (12,13,16,17,21,23,25,27,38,49,53):
   self.log.write_text(self.trace(1,n,'CalledProcessError'));r=self.get();self.assertIn('mode=absent',r);self.assertIn('f1-n'+str(n)+'-',r)
 def test_helper_without_main(self):
  self.log.write_text(self.trace(2,86).replace('in main\n','in run\n'));self.assertIn('f2-n86-p2-e6',self.get())
 def test_all_mapped_lines(self):
  for ident,cfg in self.lock['files'].items():
   for n,phase in cfg['lines'].items():self.assertIn(f'f{ident}-n{n}-p{phase}-e4',f.trace_frames(self.root,self.trace(int(ident),int(n),'AssertionError')))
 def test_gui_command_points(self):
  for n in (89,93,97,98,99,104,105,106,109):self.assertIn('f2-n'+str(n)+'-',f.trace_frames(self.root,self.trace(2,n,'TimeoutExpired',86)))
 def test_all_exceptions(self):
  for i,e in enumerate(f.ERRORS,1):self.assertIn('-e'+str(i),f.trace_frames(self.root,self.trace(1,25,e)))
 def test_unknown_exception_no_raw(self):
  self.log.write_text(self.trace(2,98,'PRIVATE_EXCEPTION'));r=self.get();self.assertIn('-e0',r);self.assertNotIn('PRIVATE',r);self.assertNotIn('/secret',r)
 def test_no_traceback_no_frames(self):self.log.write_text('PRIVATE_TOKEN\n');self.assertIn('frames=none',self.get())
 def test_source_mismatch(self):self.assertIn('binding=invalid',self.get(sha='a'*40))
 def test_manifest_mismatch(self):self.assertIn('binding=invalid',self.get(digest=lambda p:'0'*64))
 def test_stale_hash(self):
  for name in self.lock['hashes']:
   p=self.root/name;old=p.read_bytes();p.write_bytes(b'changed');self.assertIn('binding=invalid',self.get(),name);p.write_bytes(old)
 def test_protected_symlink(self):
  for name in self.lock['hashes']:
   p=self.root/name;old=p.read_bytes();p.unlink();p.symlink_to(self.log);self.assertIn('binding=invalid',self.get(),name);p.unlink();p.write_bytes(old)
 def test_nonregular_fifos(self):
  os.mkfifo(self.mode);self.assertIn('mode=invalid',self.get());self.mode.unlink()
  self.log.unlink();os.mkfifo(self.log);self.assertIn('log=invalid',self.get());self.log.unlink();self.log.write_bytes(b'')
  p=self.root/next(iter(self.lock['hashes']));old=p.read_bytes();p.unlink();os.mkfifo(p);self.assertIn('binding=invalid',self.get());p.unlink();p.write_bytes(old)
 def test_mode_duplicate(self):self.row();self.mode.write_text(self.mode.read_text()[:-1]+',"phase":"sdk"}');self.assertIn('mode=invalid',self.get())
 def test_mode_schema(self):
  for key,value in [('schema_version',True),('phase','PRIVATE\nTOKEN'),('status','PASS\nTOKEN'),('source_sha','b'*40),('source_manifest_sha256','x'*64)]:
   x=self.row();x[key]=value;self.mode.write_text(json.dumps(x));self.assertIn('mode=invalid',self.get())
 def test_mode_symlink(self):self.mode.symlink_to(self.log);self.assertIn('mode=invalid',self.get())
 def test_mode_parent_symlink(self):
  (self.root/'artifacts').rmdir();(self.root/'artifacts').symlink_to(self.root);self.assertIn('mode=invalid',self.get())
 def test_mode_oversize(self):self.mode.write_bytes(b' '*1025);self.assertIn('mode=invalid',self.get())
 def test_log_symlink(self):self.log.unlink();self.log.symlink_to(self.root/'missing');self.assertIn('log=invalid',self.get())
 def test_log_oversize(self):self.log.write_bytes(b'x'*(f.MAX_LOG+1));self.assertIn('log=invalid',self.get())
 def test_log_encoding(self):self.log.write_bytes(b'\xff');self.assertIn('log=invalid',self.get())
 def test_log_null(self):self.log.write_bytes(b'\0');self.assertIn('log=invalid',self.get())
 def test_malicious_paths_and_bounds(self):
  good=self.trace(2,98)
  for text in (good.replace(str(self.root),'/secret'),good.replace('line 98','line 0'),good.replace('line 98','line 9999'),good.replace('run_native_gui.py','evil\nrun_native_gui.py')):self.assertEqual(f.trace_frames(self.root,text),'none')
 def test_fixed_bound(self):
  text=''.join(self.trace(2,n) for n in range(1,145));r=f.trace_frames(self.root,text);self.assertLessEqual(len(r.split(',')),6);self.assertLess(len(self.get()),400)
 def test_test13_dependency_precheck_line_mapping(self):
  cfg=f.LOCK['files']['1'];self.assertEqual(cfg['line_count'],62)
  self.assertEqual(cfg['lines']['12'],6);self.assertEqual(cfg['lines']['13'],6)
  self.assertEqual(cfg['lines']['14'],2);self.assertEqual(cfg['lines']['15'],2)
  self.assertEqual(cfg['lines']['18'],4);self.assertEqual(cfg['lines']['19'],5)
  self.assertEqual(f.LOCK['source_sha'],'fb894184be81def8bc2731fe80a693ae8c5da9eb')
  self.assertEqual(f.LOCK['manifest_sha256'],'b9cb2a4cd299eeca5ef24442c32ec721059585fbaea4aa5873f69500d38ffe79')
 def test_integration_gate_unchanged(self):
  current=(pathlib.Path(__file__).with_name('addon_channel.py')).read_bytes();start=current.index(b"    if rc != 0 or timed or state['overflow']:");end=current.index(b"    if timed: fail('compile','timeout')",start)
  # Fixed baseline hash avoids dependence on historical commits in shallow CI checkout.
  self.assertEqual(hashlib.sha256(current[:start]+current[end:]).hexdigest(),'a6e3b85dc1716142e335a1c625ee5d69a3eaffc3157d5e2059929b8b82c144de')
if __name__=='__main__':unittest.main()
