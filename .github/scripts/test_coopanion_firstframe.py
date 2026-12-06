"""New synthetic-only boundary tests; no private imports or historic identity reseal."""
import copy,unittest
from coopanion_failure import safe_detail,FIRST_FRAME_PHASES
class FirstFrameBoundary(unittest.TestCase):
    def setUp(self):
        self.env={'GITHUB_SHA':'b'*40,'GITHUB_RUN_ID':'1'}
        self.d={'source_sha':'a'*40,'nonce':'synthetic-only','files_sha256':'c'*64,'catalog_sha256':'d'*64,'files':[]}
        self.binding={'sourceCommit':self.d['source_sha'],'builderCommit':self.env['GITHUB_SHA'],'runId':'1','nonce':self.d['nonce'],'filesSHA256':self.d['files_sha256'],'catalogSHA256':self.d['catalog_sha256'],'sourceLockSHA256':'e'*64,'fixtureSHA256':{k:c*64 for k,c in [('fixture/Fixture.m','1'),('fixture/PetDFYCoopanionPaths.h','2'),('fixture/probe.js','3')]}}
        self.d['files']=[{'path':'SOURCE-LOCK.json','sha256':'e'*64}]+[{'path':k,'sha256':v} for k,v in self.binding['fixtureSHA256'].items()]
        self.g={'binding':self.binding,'failure':{'phase':'RUNTIME_VALIDATE','category':'WK_GATE_FAILED'}}
        self.e={'schema':1,'phase':'WAIT_READY','sourceSHA256':'e'*64,'fixtureSHA256':dict(self.binding['fixtureSHA256']),'native':{'contextPresent':True,'kvcAvailable':True,'didFinishForwarded':True,'initialized':True,'ready':False,'closed':False,'inflight':False,'sent':1,'received':0,'frames':0},'pageQuery':'OK','page':{'dom':True,'loaded':True,'moduleEntry':False,'stage':True,'iframe':False,'moduleScript':True,'error':'RESOURCE','csp':'SCRIPT'}}
        self.r={'binding':self.binding,'status':'FAIL','category':'stage-timeout','figures':[{'figureId':'coo','frameSequences':[]}],'firstFrameDiagnostic':self.e}
    def detail(self):return safe_detail(self.g,self.r,self.d,self.env)
    def baseline(self):
        r=copy.deepcopy(self.r);r.pop('firstFrameDiagnostic',None);return safe_detail(self.g,r,self.d,self.env)
    def rejected(self):self.assertEqual(self.detail(),self.baseline());self.assertEqual(self.detail().get('runtimeCategory'),'stage-timeout')
    def test_01_fixed_phases_and_page_deadlines(self):
        for phase in FIRST_FRAME_PHASES:
            self.e['phase']=phase;self.assertEqual(self.detail()['firstFrameDiagnostic']['phase'],phase)
        self.e.pop('page')
        for q in ('NOT_ATTEMPTED','DEADLINE','ERROR','INVALID'):
            self.e['pageQuery']=q;self.assertEqual(self.detail()['firstFrameDiagnostic']['pageQuery'],q)
        self.assertEqual(self.detail()['framesObserved'],0)
    def test_02_source_and_fixture_drift(self):
        for target,key in [(self.e,'sourceSHA256'),(self.e['fixtureSHA256'],'fixture/Fixture.m'),(self.e['fixtureSHA256'],'fixture/probe.js')]:
            old=target[key];target[key]='f'*64;self.rejected();target[key]=old
        self.binding['sourceLockSHA256']='f'*64;self.rejected()
    def test_03_unknown_fields_at_every_level(self):
        for target in (self.e,self.e['native'],self.e['page'],self.e['fixtureSHA256']):
            target['rawMessage']='NEVER_EXPOSE';self.rejected();del target['rawMessage']
    def test_04_exact_types_and_bounded_counters(self):
        for key in ('sent','received','frames'):
            old=self.e['native'][key]
            for bad in (-1,65536,True,1.5,'1',None):self.e['native'][key]=bad;self.rejected()
            self.e['native'][key]=65535;self.assertIn('firstFrameDiagnostic',self.detail());self.e['native'][key]=old
        for target,key in ((self.e['native'],'ready'),(self.e['page'],'dom'),(self.e,'schema')):
            old=target[key];target[key]=1 if type(old) is bool else True;self.rejected();target[key]=old
    def test_05_no_arbitrary_strings_or_inconsistent_page(self):
        for target,key in ((self.e,'phase'),(self.e,'pageQuery'),(self.e['page'],'error'),(self.e['page'],'csp')):
            old=target[key];target[key]='SECRET/path: raw message';self.rejected();target[key]=old
        self.e['pageQuery']='DEADLINE';self.rejected();self.e['pageQuery']='OK';del self.e['page'];self.rejected()
    def test_06_precise_failure_scope(self):
        for key,value in (('phase','SIMULATOR_RUN'),('category','SUBPROCESS')):
            old=self.g['failure'][key];self.g['failure'][key]=value;self.assertNotIn('firstFrameDiagnostic',self.detail());self.g['failure'][key]=old
        for key,value in (('status','PASS_SCOPED'),('category','untrusted')):
            old=self.r[key];self.r[key]=value;self.assertNotIn('firstFrameDiagnostic',self.detail());self.r[key]=old
        self.r['binding']=dict(self.binding,nonce='drift');self.assertNotIn('firstFrameDiagnostic',self.detail())
    def test_07_malformed_optional_preserves_original_detail(self):
        for malformed in (None,[],1,'raw',{},dict(self.e,native=[]),dict(self.e,phase=[]),dict(self.e,fixtureSHA256=None)):
            self.r['firstFrameDiagnostic']=malformed;self.rejected()
    def test_08_manifest_and_outer_identity_fail_closed(self):
        self.d['files'].append(dict(self.d['files'][0]));self.rejected();self.d['files'].pop()
        old=self.d['files'][0]['sha256'];self.d['files'][0]['sha256']='f'*64;self.rejected();self.d['files'][0]['sha256']=old
        self.binding['fixtureSHA256']['fixture/probe.js']='f'*64;self.rejected()
        self.env['GITHUB_SHA']='f'*40;self.assertEqual(self.detail(),{})
if __name__=='__main__':unittest.main(verbosity=2)
