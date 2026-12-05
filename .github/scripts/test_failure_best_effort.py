"""Actual child-process regressions; supplemental diagnostics must not replace gate errors."""
import contextlib,io,pathlib,sys,tempfile,unittest
from unittest.mock import patch
import addon_channel as c
import failure_context as f

class BestEffortTests(unittest.TestCase):
 def check_gate(self,mode,output):
  with tempfile.TemporaryDirectory() as td,contextlib.ExitStack() as stack:
   project=pathlib.Path(td);sink=io.StringIO();stack.enter_context(contextlib.redirect_stdout(sink))
   stack.enter_context(patch.object(c,'classify_mode_phase',return_value=None))
   stack.enter_context(patch.object(c,'classify_private_build_failure',return_value='native-fixture'))
   stack.enter_context(patch.object(c,'classify_native_failure',return_value='native-result-status'))
   stack.enter_context(patch.object(f,'context',side_effect=RuntimeError() if output=='both_broken' else None,return_value='ADDON_FAILURE_CONTEXT binding=valid mode=absent phase=none log=valid frames=none'))
   if output!='normal':stack.enter_context(patch('builtins.print',side_effect=BrokenPipeError()))
   code='raise SystemExit(1)';timeout=3
   if mode=='timeout':code='while True: pass';timeout=0.05
   if mode=='overflow':code='print("xxxxx",flush=True)';stack.enter_context(patch.object(c,'MAX_LOG',1))
   with self.assertRaises(c.GateError) as caught:
    c.execute_private([sys.executable,'-c',code],project,{},project/'private.log',timeout=timeout,sandbox=False)
   error=caught.exception
   self.assertEqual((error.stage,error.category),('compile',{'nonzero':'native-result-status','timeout':'timeout','overflow':'log-limit'}[mode]))

def make_test(mode,output):
 def test(self):self.check_gate(mode,output)
 return test
for mode in ('nonzero','timeout','overflow'):
 for output in ('normal','broken','both_broken'):
  setattr(BestEffortTests,'test_'+mode+'_'+output,make_test(mode,output))
if __name__=='__main__':unittest.main()
