import unittest,tempfile,pathlib,json,os
from unittest.mock import patch
import coopanion_channel as c
class FetchBranchGate(unittest.TestCase):
 def probe(self,state='disabled_manually',count=0):
  calls=[];stopped=RuntimeError('SYNTHETIC_STOP_AFTER_PRIVATE_GATES')
  def download(url,headers,limit):
   calls.append(url)
   if '/actions/workflows?' in url:
    return json.dumps({'total_count':1,'workflows':[{'id':418806017,'path':'.github/workflows/build.yml','state':state}]}).encode()
   if '/actions/runs?' in url:return json.dumps({'total_count':count}).encode()
   raise stopped
  with tempfile.TemporaryDirectory() as t:
   (pathlib.Path(t)/'public-cache').mkdir()
   with patch.object(c,'binding'),patch.object(c,'work',return_value=pathlib.Path(t)),patch.object(c,'download',side_effect=download),patch.dict(os.environ,{'GH_TOKEN':'SYNTHETIC_NEVER_REAL_TOKEN'}):
    try:c.fetch({'source_sha':'a'*40,'files':[{'path':'build-tools/apple_gate.py'}]})
    except Exception as e:return calls,e,stopped
  self.fail('Expected fail-closed or controlled synthetic stop')
 def test_exact_new_branch_zero_runs_before_contents(self):
  calls,e,stop=self.probe();self.assertIs(e,stop);self.assertEqual(len(calls),3)
  self.assertEqual(calls[1],'https://api.github.com/repos/'+c.REPO+'/actions/runs?branch=test%2Fcoopanion-wk-terminaltransport-20261207&per_page=1')
  self.assertIn('/contents/CoopanionSource/',calls[2])
 def test_enabled_workflow_still_rejected(self):
  calls,e,_=self.probe(state='active');self.assertIsInstance(e,c.Gate);self.assertEqual(len(calls),1)
 def test_nonzero_branch_runs_still_rejected(self):
  calls,e,_=self.probe(count=1);self.assertIsInstance(e,c.Gate);self.assertEqual(len(calls),2)
if __name__=='__main__':unittest.main()
