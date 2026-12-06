import copy,importlib.util,json,os,pathlib,subprocess,sys,tempfile,unittest
from unittest.mock import patch
import coopanion_channel as c
from coopanion_evidence import validate,IDS,NEG
class Boundary(unittest.TestCase):
 def test_paths_positive(self):
  self.assertEqual(c.canonical('project/a b.m'),'project/a b.m')
 def test_paths_negative(self):
  for x in ('../x','/x','a/../b','a//b','a\\b','a\nx','./x','a/'):
   with self.subTest(x=x),self.assertRaises(c.Gate):c.canonical(x)
 def test_bytes_positive(self):
  b=b'abc';c.verify(b,{'size':3,'oid':c.oid(b),'sha256':c.sha(b)})
 def test_bytes_negative(self):
  with self.assertRaises(c.Gate):c.verify(b'abc',{'size':3,'oid':'0'*40,'sha256':'0'*64})
 def test_env(self):
  with patch.dict(os.environ,{'GH_TOKEN':'synthetic-secret','ACTIONS_RUNTIME_TOKEN':'synthetic-runtime'}):
   self.assertNotIn('GH_TOKEN',c.private_env());self.assertNotIn('ACTIONS_RUNTIME_TOKEN',c.private_env())
 def test_redirect(self):
  with self.assertRaises(c.Gate):c.NoRedirect().redirect_request(None,None,None,None,None,None)
 def test_binding(self):
  env={'GITHUB_REPOSITORY':'taikulayyds/Dafeiyu-Pet-build','GITHUB_REF':c.BRANCH,'GITHUB_EVENT_NAME':'workflow_dispatch','SOURCE_REPO':c.REPO,'SOURCE_PATH':'CoopanionSource','SOURCE_SHA':'a'*40,'GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1'}
  with patch.dict(os.environ,env,clear=True):c.binding({'source_sha':'a'*40})
  for key,value in [('GITHUB_REF','refs/heads/main'),('SOURCE_SHA','$(evil)'),('GITHUB_RUN_ATTEMPT','2'),('SOURCE_REPO','evil/repo')]:
   with patch.dict(os.environ,{**env,key:value},clear=True),self.assertRaises(c.Gate):c.binding({'source_sha':'a'*40})
 def test_invalid_cli_no_echo(self):
  r=subprocess.run([sys.executable,str(pathlib.Path(c.__file__)),'private-source-never-print'],capture_output=True,text=True)
  self.assertNotIn('private-source-never-print',r.stdout+r.stderr);self.assertNotEqual(r.returncode,0)
 def test_receipt_positive_and_negatives(self):
  from coopanion_testdata import sample
  d,build,runtime,env=sample()
  self.assertEqual(len(validate(d,build,runtime,env)['figures']),6)
  mutations=[lambda r:r['binding'].update(nonce='wrong'),lambda r:r['negatives'].pop(),lambda r:r['negatives'][0].update({'pass':False}),lambda r:r['figures'][0].update(frames=0),lambda r:r['figures'][0].update(readyWordsSHA256='0'*64),lambda r:r['figures'].pop(),lambda r:r.update(status='PASS'),lambda r:r['negatives'][0].update(case='fake')]
  for m in mutations:
   r=copy.deepcopy(runtime);m(r)
   with self.assertRaises((c.Gate,KeyError)):validate(d,build,r,env)
if __name__=='__main__':unittest.main()
