import copy,json,unittest
from coopanion_testdata import sample
from coopanion_evidence import validate
from coopanion_channel import Gate
from coopanion_failure import safe_detail
class ParentReview(unittest.TestCase):
 def test_strict_command_and_frame_mutations(self):
  d,b,r,e=sample();validate(d,b,r,e)
  changes=[lambda x:x['figures'][0]['commands'][0].update(id='fake'),lambda x:x['figures'][0]['commands'][0].update(accepted=False,expected=False),lambda x:x['figures'][0]['commands'][0].update(ackSeq=1),lambda x:x['figures'][0]['commands'][1].update(requestId='r0'),lambda x:x['figures'][0]['frameSequences'].reverse(),lambda x:x['figures'][0].update(initialScheme='fake'),lambda x:x['binding'].update(fixtureSHA256={})]
  for mutate in changes:
   x=copy.deepcopy(r);mutate(x)
   with self.assertRaises((Gate,KeyError)):validate(d,b,x,e)
 def test_exact_native_source_map(self):
  d,b,r,e=sample();b['binding']['sources']['extra.h']='1'*64;r['binding']=copy.deepcopy(b['binding'])
  with self.assertRaises(Gate):validate(d,b,r,e)
 def test_source_lock_binding(self):
  d,b,r,e=sample();b['binding']['sourceLockSHA256']='1'*64;r['binding']=copy.deepcopy(b['binding'])
  with self.assertRaises(Gate):validate(d,b,r,e)
 def test_fixed_failure_only(self):
  d,b,r,e=sample();b['failure']={'phase':'NATIVE_ARM64','category':'SUBPROCESS'};b['subprocessFailure']={'commandID':'arm64-arm64-PetDFYCoopanionMain','exitCode':1,'category':'EXIT_NONZERO','raw':'NEVER_EXPORT'}
  out=safe_detail(b,{},d,e);self.assertEqual(out['exitCode'],1);self.assertNotIn('NEVER_EXPORT',json.dumps(out))
  b['subprocessFailure']['commandID']='PRIVATE_SOURCE_SECRET';self.assertNotIn('commandID',safe_detail(b,{},d,e))
  b['failure']['category']='PRIVATE_SOURCE_SECRET';self.assertNotIn('apple_category',safe_detail(b,{},d,e))
 def test_unbound_failure_rejected(self):
  d,b,r,e=sample();b['binding']['nonce']='wrong';self.assertEqual(safe_detail(b,{},d,e),{})
 def test_scoped_runtime_failure(self):
  d,b,r,e=sample();r['status']='FAIL';r['category']='stage-timeout';self.assertEqual(safe_detail(b,r,d,e)['runtimeCategory'],'stage-timeout')
  r['category']='PRIVATE_SOURCE_SECRET';self.assertNotIn('runtimeCategory',safe_detail(b,r,d,e))
 def test_invalid_cli_has_no_workspace_side_effect(self):
  import os,tempfile,pathlib,subprocess,sys,coopanion_channel as c
  with tempfile.TemporaryDirectory() as t:
   r=subprocess.run([sys.executable,c.__file__,'private-source-never-print'],env=dict(os.environ,RUNNER_TEMP=t),capture_output=True,text=True)
   self.assertNotEqual(r.returncode,0);self.assertNotIn('private-source-never-print',r.stdout+r.stderr)
   self.assertEqual(list(pathlib.Path(t).iterdir()),[])
 def test_http403_diagnostic_no_private_text(self):
  from unittest.mock import patch
  import urllib.error,coopanion_channel as c
  error=urllib.error.HTTPError('https://private.invalid/SECRET',403,'SECRET',{},None)
  with patch.object(c.urllib.request.OpenerDirector,'open',side_effect=error),self.assertRaises(Gate):
   c.download('https://api.github.com/repos/'+c.REPO+'/actions/workflows?per_page=100',{'Authorization':'Bearer SYNTHETIC_SECRET'},100)
  self.assertEqual(c.transport_summary(),{'operation':'PRIVATE_WORKFLOWS','category':'HTTP_ERROR','status':403})
  self.assertNotIn('SECRET',json.dumps(c.transport_summary()));c.TRANSPORT.clear()
if __name__=='__main__':unittest.main()
