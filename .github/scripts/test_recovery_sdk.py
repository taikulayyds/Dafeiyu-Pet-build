import unittest,tempfile,pathlib,json
import recovery_sdk as r
ROOT='/Applications/Xcode.app/Contents/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator26.5.sdk/'
def diag(path,message,n=21,c=9):return f'{ROOT}{path}:{n}:{c}: fatal error: {message}'
class Tests(unittest.TestCase):
 def test_known_header(self):
  p=next(iter(r.HEADERS));self.assertEqual(r.details(diag(p,"'PRIVATE_TOKEN' file not found")),[{'header':r.HEADERS[p],'line':21,'include':0,'missing':True}])
 def test_known_include(self):
  p=next(iter(r.INCLUDES));self.assertEqual(r.details(diag('UNKNOWN.h',"'"+p+"' file not found"))[0]['include'],r.INCLUDES[p])
 def test_no_arbitrary_string(self):self.assertNotIn('PRIVATE_TOKEN',json.dumps(r.details(diag('PRIVATE_TOKEN',"'PRIVATE_TOKEN' file not found"))))
 def test_limit(self):self.assertEqual(len(r.details('\n'.join(diag('UNKNOWN.h','expected expression',n) for n in range(1,30)))),4)
 def test_duplicate(self):self.assertEqual(len(r.details('\n'.join([diag('UNKNOWN.h','expected expression')]*9))),1)
 def test_prefix(self):self.assertEqual(r.details('prefix '+diag('UNKNOWN.h','expected expression')),[])
 def test_bounds(self):
  for n,c in ((0,1),(65536,1),(1,0),(1,10001)):self.assertEqual(r.details(diag('UNKNOWN.h','expected expression',n,c)),[])
 def test_conditional_subframework(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'System/Library/SubFrameworks/UIUtilities.framework/Headers/UIDefines.h';p.parent.mkdir(parents=True);p.write_text('')
   self.assertIsNotNone(r.missing_subframework(diag('UNKNOWN.h',"'UIUtilities/UIDefines.h' file not found"),d))
   self.assertIsNone(r.missing_subframework(diag('UNKNOWN.h',"'PRIVATE_TOKEN' file not found"),d))
if __name__=='__main__':unittest.main()
