import copy,json,unittest
from unittest.mock import patch
from coopanion_failure import safe_detail,COMPILER_SOURCES
class CompilerPrivacyTests(unittest.TestCase):
 def setUp(self):
  self.d={'source_sha':'a'*40,'nonce':'b'*64,'files_sha256':'c'*64,'catalog_sha256':'d'*64,'files':[{'path':p,'sha256':str(i)*64} for i,p in enumerate(COMPILER_SOURCES.values(),1)]}
  self.env={'GITHUB_SHA':'e'*40,'GITHUB_RUN_ID':'123'}
  self.binding={'sourceCommit':self.d['source_sha'],'builderCommit':self.env['GITHUB_SHA'],'runId':'123','nonce':self.d['nonce'],'filesSHA256':'c'*64,'catalogSHA256':'d'*64}
  self.row={'sourceID':'FIXTURE','line':209,'severity':'error','category':'DEPRECATED','sourceSHA256':'1'*64}
  self.g={'binding':copy.deepcopy(self.binding),'failure':{'phase':'SIMULATOR_BUILD','category':'SUBPROCESS'},'subprocessFailure':{'commandID':'fixture-build','category':'EXIT_NONZERO','exitCode':1},'compilerDiagnostics':[self.row]}
 def result(self):return safe_detail(self.g,{},self.d,self.env)
 def original(self,r):
  self.assertEqual({k:v for k,v in r.items() if k!='compilerDiagnostics'},{'apple_phase':'SIMULATOR_BUILD','apple_category':'SUBPROCESS','commandID':'fixture-build','exitCode':1,'subprocessCategory':'EXIT_NONZERO'})
 def reject(self):
  r=self.result();self.assertNotIn('compilerDiagnostics',r);self.original(r)
 def test_positive(self):
  r=self.result();self.assertEqual(r['compilerDiagnostics'],[self.row]);self.original(r)
 def test_all_sources(self):
  for i,s in enumerate(COMPILER_SOURCES,1):
   self.g['compilerDiagnostics']=[dict(self.row,sourceID=s,sourceSHA256=str(i)*64)];self.assertIn('compilerDiagnostics',self.result())
 def test_lines(self):
  for x in [0,-1,10001,True,1.0,'209',None]:
   with self.subTest(x=x):self.g['compilerDiagnostics']=[dict(self.row,line=x)];self.reject()
 def test_unknown_ids(self):
  for x in ['Fixture.m','../../secret','HEADER','MAIN\nsecret',{},None]:
   with self.subTest(x=x):self.g['compilerDiagnostics']=[dict(self.row,sourceID=x)];self.reject()
 def test_unknown_severity_category(self):
  for field in ['severity','category']:
   for value in ['secret raw diagnostic',{},[],None]:
    self.g['compilerDiagnostics']=[dict(self.row,**{field:value})];self.reject()
 def test_hash_drift(self):
  for value in ['2'*64,'1'*63,'z'*64,None]:
   self.g['compilerDiagnostics']=[dict(self.row,sourceSHA256=value)];self.reject()
 def test_unknown_extra_field(self):
  self.g['compilerDiagnostics']=[dict(self.row,message='PRIVATE_SECRET')];self.reject();self.assertNotIn('PRIVATE_SECRET',json.dumps(self.result()))
 def test_size_type(self):
  for value in [None,{},'raw',[self.row]*5,[None],[{}]]:
   self.g['compilerDiagnostics']=value;self.reject()
 def test_empty_and_missing(self):
  self.g.pop('compilerDiagnostics');self.reject();self.g['compilerDiagnostics']=[];self.reject()
 def test_binding_drift(self):
  for field in self.binding:
   self.g['binding']=dict(self.binding,**{field:'wrong'});self.assertEqual(self.result(),{})
 def test_only_correct_stage(self):
  for field,value in [('phase','NATIVE_ARM64'),('category','SUBPROCESS_TIMEOUT')]:
   self.g['failure']=dict(self.g['failure'],**{field:value});self.assertNotIn('compilerDiagnostics',self.result())
 def test_only_correct_subprocess(self):
  for field,value in [('commandID','fixture-sign'),('category','TIMEOUT')]:
   self.g['subprocessFailure']=dict(self.g['subprocessFailure'],**{field:value});self.assertNotIn('compilerDiagnostics',self.result())
 def test_exception_preserves_original(self):
  with patch('coopanion_failure.compiler_detail',side_effect=RuntimeError('PRIVATE_SECRET')):
   self.reject();self.assertNotIn('PRIVATE_SECRET',json.dumps(self.result()))
 def test_partial_invalid_whole_array_rejected(self):
  self.g['compilerDiagnostics']=[self.row,dict(self.row,line=0)];self.reject()
 def test_link_positive(self):
  for link in ['LINK_UNDEFINED','LINK_PLATFORM','LINK_OTHER']:
   self.g['compilerLinkCategory']=link;self.assertEqual(self.result()['compilerLinkCategory'],link)
 def test_link_reject_raw_types(self):
  for link in ['raw PRIVATE_SECRET',True,{},[],None]:
   self.g['compilerLinkCategory']=link;self.assertNotIn('compilerLinkCategory',self.result());self.original(self.result())
 def test_link_wrong_stage_or_command(self):
  self.g['compilerLinkCategory']='LINK_UNDEFINED'
  self.g['subprocessFailure']['commandID']='fixture-sign';self.assertNotIn('compilerLinkCategory',self.result())
  self.g['subprocessFailure']['commandID']='fixture-build';self.g['failure']['phase']='NATIVE_ARM64';self.assertNotIn('compilerLinkCategory',self.result())
 def test_link_binding_drift(self):
  self.g['compilerLinkCategory']='LINK_UNDEFINED';self.g['binding']['nonce']='wrong';self.assertEqual(self.result(),{})
if __name__=='__main__':unittest.main()
