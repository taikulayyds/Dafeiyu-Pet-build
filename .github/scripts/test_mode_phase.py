import copy,hashlib,json,os,pathlib,tempfile,unittest
from unittest.mock import patch
import mode_phase as m
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name);self.p=self.root/'artifacts/mode-phase.json';self.p.parent.mkdir();self.file=self.root/'approved.py';self.file.write_text('synthetic-approved');self.lock={'approved.py':hashlib.sha256(self.file.read_bytes()).hexdigest()};self.row={'schema_version':1,'phase':'compile','status':'RUNNING','source_sha':'a'*40,'source_manifest_sha256':'b'*64};self.write();self.patch=patch.object(m,'LOCK',self.lock);self.patch.start();self.addCleanup(self.patch.stop)
 def write(self,row=None):self.p.write_text(json.dumps(self.row if row is None else row))
 def get(self):return m.classify(self.root,'a'*40,lambda p:'b'*64)
 def native(self,text,phase='native-result',status='RUNNING'):
  self.log=self.root/'native.log';self.row.update(phase=phase,status=status);self.write()
  if text is None:
   if self.log.exists() or self.log.is_symlink():self.log.unlink()
  else:self.log.write_bytes(text if isinstance(text,bytes) else text.encode('utf-8'))
  return m.classify(self.root,'a'*40,lambda p:'b'*64,self.log)
 def test_native_result_exact_require_sites_are_fixed_enums(self):
  for digest,site in m._REQUIRE_HASHES.items():
   message='fixture-only-'+site
   log=f"*** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: '{message}'\n{m._NATIVE_FAILURE}\n"
   with self.subTest(site=site),patch.object(m,'_REQUIRE_HASHES',{hashlib.sha256(message.encode()).hexdigest():site}):
    result=self.native(log)
    self.assertEqual(result,'native-mode-native-result-assertion-'+site)
    self.assertNotIn(message,result)
 def test_native_result_structured_simctl_error(self):
  log=('An error was encountered processing the command (domain=FBSOpenApplicationServiceErrorDomain, code=4): private detail\n'+m._NATIVE_FAILURE+'\n')
  result=self.native(log)
  self.assertEqual(result,'native-mode-native-result-simctl-launch-error')
  self.assertNotIn('private detail',result)
 def test_native_result_missing_pass_is_unknown(self):
  self.assertEqual(self.native(m._NATIVE_FAILURE+'\n'),'native-mode-native-result-unknown')
 def test_native_result_legacy_fallback_is_unchanged(self):
  self.assertEqual(self.native('opaque simulator output\n'),'native-mode-native-result-failed')
 def test_native_result_missing_log_is_unknown_not_fake_rc(self):
  self.assertEqual(self.native(None),'native-mode-native-result-unknown')
 def test_native_result_wrong_binding_message_and_pseudomarkers(self):
  variants=(
   "*** Terminating app due to uncaught exception 'OtherException', reason: 'fixture-only-03'",
   "*** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03 EXTRA'",
   "prefix *** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03'",
   "Traceback: Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03'",
   'An error was encountered processing the command (domain=OtherDomain, code=4): private detail',
   'An error was encountered processing the command (domain=FBSOpenApplicationServiceErrorDomain, code=x): private detail',
   'simctl launch failed: private detail',
  )
  for line in variants:
   with self.subTest(sample=line[:24]):
    self.assertEqual(self.native(line+'\n'+m._NATIVE_FAILURE+'\n'),'native-mode-native-result-unknown')
 def test_native_result_duplicate_and_multiple_matches_are_unknown(self):
  assertion="*** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03'"
  simctl='An error was encountered processing the command (domain=FBSOpenApplicationServiceErrorDomain, code=4): private detail'
  with patch.object(m,'_REQUIRE_HASHES',{hashlib.sha256(b'fixture-only-03').hexdigest():'03'}):
   for lines in ((assertion,assertion,m._NATIVE_FAILURE),(assertion,simctl,m._NATIVE_FAILURE)):
    self.assertEqual(self.native('\n'.join(lines)+'\n'),'native-mode-native-result-unknown')
 def test_native_result_duplicate_failure_marker_is_unknown(self):
  self.assertEqual(self.native(m._NATIVE_FAILURE+'\n'+m._NATIVE_FAILURE+'\n'),'native-mode-native-result-unknown')
 def test_native_result_pass_marker_never_overrides_running_failure(self):
  self.assertEqual(self.native(m._NATIVE_PASS+'\n'+m._NATIVE_FAILURE+'\n'),'native-mode-native-result-unknown')
  self.assertEqual(self.native(m._NATIVE_PASS+'\n'),'native-mode-native-result-failed')
 def test_native_result_does_not_change_pass_skip_semantics(self):
  log="*** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03'\n"+m._NATIVE_FAILURE+'\n'
  for status in ('PASS','SKIP'):self.assertIsNone(self.native(log,status=status))
 def test_native_result_only_runs_in_native_result_phase(self):
  log="*** Terminating app due to uncaught exception 'PetDFYAddonModeTestFailure', reason: 'fixture-only-03'\n"+m._NATIVE_FAILURE+'\n'
  self.assertEqual(self.native(log,phase='launch'),'native-mode-launch-failed')
 def test_native_result_invalid_utf8_and_nul_are_unknown(self):
  for raw in (bytes([255]),b'private'+bytes([0])+b'text'):
   self.assertEqual(self.native(raw),'native-mode-native-result-unknown')
 def test_native_result_empty_and_control_text_are_unknown(self):
  for raw in (b'',b'private'+bytes([1])+b'text'):
   self.assertEqual(self.native(raw),'native-mode-native-result-unknown')
 def test_native_result_symlink_directory_and_fifo_are_unknown(self):
  self.log=self.root/'native.log';self.row.update(phase='native-result',status='RUNNING');self.write()
  self.log.symlink_to(self.p)
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-native-result-unknown')
  self.log.unlink();self.log.mkdir()
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-native-result-unknown')
  self.log.rmdir();os.mkfifo(self.log)
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-native-result-unknown')
 def test_native_result_oversize_and_long_line_are_unknown(self):
  self.assertEqual(self.native(b'x'*(m.MAX_NATIVE_RESULT_LOG+1)),'native-mode-native-result-unknown')
  self.assertEqual(self.native(b'x'*8193+b'\n'),'native-mode-native-result-unknown')
 def test_native_result_sensitive_text_is_never_returned(self):
  secret='TOKEN=do-not-echo /private/path original assertion'
  result=self.native(secret+'\n'+m._NATIVE_FAILURE+'\n')
  self.assertEqual(result,'native-mode-native-result-unknown')
  self.assertNotIn(secret,result)
 def test_native_result_source_binding_is_still_mandatory(self):
  self.log=self.root/'native.log';self.log.write_text(m._NATIVE_FAILURE+'\n')
  self.row['phase']='native-result';self.row['source_sha']='c'*40;self.write()
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-diagnostic-invalid')
  self.row['source_sha']='a'*40;self.row['source_manifest_sha256']='c'*64;self.write()
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-diagnostic-invalid')
 def test_native_result_duplicate_receipt_keys_remain_rejected(self):
  self.row['phase']='native-result';self.write()
  self.p.write_text(json.dumps(self.row)[:-1]+',"status":"RUNNING"}')
  self.log=self.root/'native.log';self.log.write_text(m._NATIVE_FAILURE+'\n')
  self.assertEqual(m.classify(self.root,'a'*40,lambda p:'b'*64,self.log),'native-mode-diagnostic-invalid')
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
