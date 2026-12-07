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
class FirstFrameV2(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        FirstFrameBoundary.setUp(self)
        self.e.update(schema=2,closeReason='JAVASCRIPT_ERROR',initEval='JS_EXCEPTION',didFinishCount=1,finishPath='INDEX',cache={'TOP':{'observation':'OBSERVED','state':copy.deepcopy(self.e['page'])},'CHILD':{'observation':'NOT_OBSERVED'}})
    def test_v2_01_fixed_enums_and_not_observed(self):
        for key,values in {'closeReason':['NONE','JAVASCRIPT_ERROR','UNEXPECTED_NAVIGATION','OUTBOUND_SHAPE','OTHER'],'initEval':['NOT_CALLED','PENDING','OK','JS_EXCEPTION','PROCESS_TERMINATED','OTHER_WK','OTHER_DOMAIN'],'finishPath':['NONE','INDEX','FRAME','OTHER']}.items():
            for value in values:self.e[key]=value;self.assertEqual(self.detail()['firstFrameDiagnostic'][key],value)
        self.e['cache']={k:{'observation':'NOT_OBSERVED'} for k in ('TOP','CHILD')}
        self.assertEqual(self.detail()['firstFrameDiagnostic']['cache'],self.e['cache'])
    def test_v2_02_unknown_enum_and_exact_keys(self):
        for key in ('closeReason','initEval','finishPath'):
            old=self.e[key]
            for bad in ('raw/path',None,[],1):self.e[key]=bad;self.rejected()
            self.e[key]=old
        for target in (self.e,self.e['cache'],self.e['cache']['TOP'],self.e['cache']['TOP']['state']):
            target['raw']='NEVER_EXPOSE';self.rejected();del target['raw']
    def test_v2_03_exact_types_and_saturation(self):
        for value in (0,1,2,3):self.e['didFinishCount']=value;self.assertIn('firstFrameDiagnostic',self.detail())
        for value in (-1,4,True,1.5,'1',None):self.e['didFinishCount']=value;self.rejected()
        self.e['didFinishCount']=1
        for key in ('dom','loaded','moduleEntry','stage','iframe','moduleScript'):
            state=self.e['cache']['TOP']['state'];old=state[key];state[key]=1;self.rejected();state[key]=old
        self.e['schema']=True;self.rejected()
    def test_v2_04_hashes_binding_manifest(self):
        for target,key in ((self.e,'sourceSHA256'),(self.e['fixtureSHA256'],'fixture/Fixture.m'),(self.e['fixtureSHA256'],'fixture/probe.js')):
            old=target[key];target[key]='f'*64;self.rejected();target[key]=old
        self.d['files'].append(dict(self.d['files'][0]));self.rejected();self.d['files'].pop()
        self.d['files'][0]['sha256']='f'*64;self.rejected();self.d['files'][0]['sha256']='e'*64
        self.r['binding']=dict(self.binding,nonce='drift');self.assertNotIn('firstFrameDiagnostic',self.detail())
    def test_v2_05_original_failure_scope(self):
        for target,key,value in ((self.g['failure'],'phase','SIMULATOR_RUN'),(self.g['failure'],'category','SUBPROCESS'),(self.r,'status','PASS_SCOPED'),(self.r,'category','untrusted')):
            old=target[key];target[key]=value;self.assertNotIn('firstFrameDiagnostic',self.detail());target[key]=old
        self.env['GITHUB_SHA']='f'*40;self.assertEqual(self.detail(),{})
    def test_v2_06_cache_shapes_and_page_consistency(self):
        for value in (None,[],{}, {'TOP':{'observation':'NOT_OBSERVED'}}, {'TOP':{'observation':'NOT_OBSERVED','state':{}},'CHILD':{'observation':'NOT_OBSERVED'}}):
            old=self.e['cache'];self.e['cache']=value;self.rejected();self.e['cache']=old
        for key in ('error','csp'):
            state=self.e['cache']['TOP']['state'];old=state[key];state[key]='raw';self.rejected();state[key]=old
        self.e['pageQuery']='DEADLINE';self.rejected();del self.e['page'];self.assertIn('firstFrameDiagnostic',self.detail())
    def test_v2_07_schema1_still_rejects_v2_fields(self):
        self.e['schema']=1;self.rejected()
    def test_v2_08_malformed_optional_preserves_failure(self):
        for value in (None,[],1,'raw',{},dict(self.e,native=[]),dict(self.e,cache={'TOP':{},'CHILD':{}})):
            self.r['firstFrameDiagnostic']=value;self.rejected()

# Public synthetic schema tests only: no private files, baseline paths, or environment.
class BridgeRejectDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    OLD=('NONE','JAVASCRIPT_ERROR','UNEXPECTED_NAVIGATION','OUTBOUND_SHAPE','OTHER')
    NEW=('FRAME_SHAPE','MESSAGE_FIELDS','READY_SHAPE','READY_VOCAB','EMPTY_VOCAB','ACK_SHAPE','UNKNOWN_ACK','MESSAGE_SHAPE','MESSAGE_SEQUENCE','MESSAGE_RATE','BRIDGE_UNKNOWN_MESSAGE','BRIDGE_ERROR_MESSAGE')
    def setUp(self):FirstFrameV2.setUp(self)
    def test_01_all_new_fixed_values(self):
        for value in self.NEW:
            self.e['closeReason']=value
            self.assertEqual(self.detail()['firstFrameDiagnostic']['closeReason'],value)
    def test_02_unknown_and_raw_values_fail_closed(self):
        for value in ('BRIDGE_ERROR_MESSAGE raw/path','FRAME_LAYOUT_SIZE','error','SECRET/path',None,[],{},1,True):
            self.e['closeReason']=value;self.rejected()
    def test_03_extra_fields_never_projected(self):
        self.e['closeReason']='BRIDGE_ERROR_MESSAGE'
        for target in (self.e,self.e['native'],self.e['cache'],self.e['cache']['TOP'],self.e['fixtureSHA256']):
            target['rawMessage']='NEVER_EXPOSE';self.rejected();del target['rawMessage']
    def test_04_new_values_require_source_hash(self):
        self.e['closeReason']='FRAME_SHAPE'
        for target,key in ((self.e,'sourceSHA256'),(self.binding,'sourceLockSHA256'),(self.d['files'][0],'sha256')):
            value=target[key];target[key]='f'*64;self.rejected();target[key]=value
    def test_05_new_values_require_fixture_hash(self):
        self.e['closeReason']='BRIDGE_ERROR_MESSAGE'
        for key in self.e['fixtureSHA256']:
            value=self.e['fixtureSHA256'][key];self.e['fixtureSHA256'][key]='f'*64;self.rejected();self.e['fixtureSHA256'][key]=value
    def test_06_all_old_schema2_values_remain(self):
        for value in self.OLD:
            self.e['closeReason']=value
            self.assertEqual(self.detail()['firstFrameDiagnostic']['closeReason'],value)
    def test_07_schema1_still_compatible_and_strict(self):
        FirstFrameBoundary.setUp(self)
        self.assertEqual(self.detail()['firstFrameDiagnostic']['schema'],1)
        self.e['closeReason']='FRAME_SHAPE';self.rejected()

# Independent optional first-tick diagnostics: synthetic only, no filesystem input.
class TickDeliveryDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        FirstFrameV2.setUp(self)
        self.tick={'schema':1,'evaluate':'NOT_CALLED','TOP':{'observation':'NOT_OBSERVED'},'CHILD':{'observation':'NOT_OBSERVED'}}
        self.e['tickDelivery']=self.tick
    def test_tick_01_all_fixed_values_and_scope_records(self):
        from coopanion_failure import TICK_EVALUATE,TICK_PHASES
        for value in TICK_EVALUATE:
            self.tick['evaluate']=value
            self.assertEqual(self.detail()['firstFrameDiagnostic']['tickDelivery'],self.tick)
        for scope,phases in TICK_PHASES.items():
            for phase in phases:
                for fault in ('NONE','CAUGHT'):
                    self.tick[scope]={'observation':'OBSERVED','phase':phase,'fault':fault}
                    self.assertEqual(self.detail()['firstFrameDiagnostic']['tickDelivery'],self.tick)
    def test_tick_02_exact_types_keys_raw_and_scope_enums(self):
        good=copy.deepcopy(self.tick)
        for key,values in {'schema':[True,'1',0,2,None,[]],'evaluate':['raw',None,[],1,True],'TOP':[[],None,{}, {'observation':'OBSERVED','phase':'STEP_ENTER','fault':'NONE'}], 'CHILD':[{'observation':'OBSERVED','phase':'CHILD_TICK_POSTED','fault':'NONE'},{'observation':'NOT_OBSERVED','phase':'TICK_ACCEPTED'}]}.items():
            for value in values:
                self.tick[key]=value;self.rejected();self.tick.clear();self.tick.update(copy.deepcopy(good))
        for target in (self.tick,self.tick['TOP'],self.tick['CHILD']):
            target['raw']='NEVER_EXPOSE';self.rejected();del target['raw']
        for scope in ('TOP','CHILD'):
            for key in ('observation','phase','fault'):
                for bad in ('raw/path',None,[],1,True):
                    r={'observation':'OBSERVED','phase':'TICK_ACCEPTED','fault':'NONE'};r[key]=bad;self.tick[scope]=r;self.rejected()
            self.tick[scope]={'observation':'NOT_OBSERVED'}
        for bad in (None,[],1,'raw',{}):
            self.e['tickDelivery']=bad;self.rejected()
    def test_tick_03_optional_never_rescues_source_fixture_or_base(self):
        for target,key in ((self.e,'sourceSHA256'),(self.binding,'sourceLockSHA256'),(self.d['files'][0],'sha256')):
            value=target[key];target[key]='f'*64;self.rejected();target[key]=value
        for key in self.e['fixtureSHA256']:
            value=self.e['fixtureSHA256'][key];self.e['fixtureSHA256'][key]='f'*64;self.rejected();self.e['fixtureSHA256'][key]=value
        for target,key,bad in ((self.e,'closeReason','raw'),(self.e,'initEval','raw'),(self.e['native'],'frames',True),(self.e,'cache',{})):
            value=target[key];target[key]=bad;self.rejected();target[key]=value
        self.d['files'].append(dict(self.d['files'][0]));self.rejected()
    def test_tick_04_absence_old_schema1_schema2_and_old_reader(self):
        import coopanion_failure as f
        self.e.pop('tickDelivery')
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_base(self.g,self.r,self.d))
        self.e['tickDelivery']=self.tick
        self.assertIsNone(f._first_frame_detail_v2_base(self.g,self.r,self.d)) # old reader rejects, not transparent compatibility
        FirstFrameBoundary.setUp(self)
        self.assertEqual(self.detail()['firstFrameDiagnostic']['schema'],1)
        self.e['tickDelivery']=self.tick;self.rejected()


# Four public synthetic-only tests; no local/private fixture or filesystem input.
class MainReturnDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        TickDeliveryDiagnostic.setUp(self)
        self.main={'schema':1,'observation':'OBSERVED','site':'CHILD_CATCH','path':'CHILD_ENVELOPE'}
        self.e['mainReturn']=self.main
    def test_main_01_exact_all_site_path_pairs(self):
        from coopanion_failure import MAIN_RETURN_PATHS,MAIN_RETURN_OTHER_SITES
        for path in MAIN_RETURN_PATHS:
            self.main.update(site='CHILD_CATCH',path=path)
            self.assertEqual(self.detail()['firstFrameDiagnostic']['mainReturn'],self.main)
        for site in MAIN_RETURN_OTHER_SITES:
            self.main.update(site=site,path='NONE')
            self.assertEqual(self.detail()['firstFrameDiagnostic']['mainReturn'],self.main)
        self.e['mainReturn']={'schema':1,'observation':'NOT_OBSERVED'}
        self.assertEqual(self.detail()['firstFrameDiagnostic']['mainReturn'],self.e['mainReturn'])
    def test_main_02_types_extra_raw_and_pairs_fail_closed(self):
        good=copy.deepcopy(self.main)
        for key,values in {'schema':[True,'1',0,2,None,[]],'observation':['raw',None,[],1,True], 'site':['RAW',None,[],{},1,True], 'path':['raw/path',None,[],{},1,True,'NONE']}.items():
            for value in values:
                self.e['mainReturn']=dict(good,**{key:value});self.rejected()
        for site,path in [('TICK_TIMER','CHILD_ENVELOPE'),('CHILD_CATCH','NONE'),('OTHER_FAIL','CHILD_RATE')]:
            self.e['mainReturn']=dict(good,site=site,path=path);self.rejected()
        for value in (None,[],1,'raw',{},dict(good,raw='NEVER_EXPOSE'),{'schema':1,'observation':'NOT_OBSERVED','site':'TICK_TIMER'}):
            self.e['mainReturn']=value;self.rejected()
    def test_main_03_complete_tick_source_fixture_and_base_required(self):
        for target,key in ((self.e,'sourceSHA256'),(self.binding,'sourceLockSHA256'),(self.d['files'][0],'sha256')):
            old=target[key];target[key]='f'*64;self.rejected();target[key]=old
        for key in self.e['fixtureSHA256']:
            old=self.e['fixtureSHA256'][key];self.e['fixtureSHA256'][key]='f'*64;self.rejected();self.e['fixtureSHA256'][key]=old
        for target,key,bad in ((self.e,'tickDelivery',{}),(self.tick,'evaluate','raw'),(self.tick,'TOP',{'observation':'OBSERVED','phase':'STEP_ENTER','fault':'NONE'}),(self.e,'cache',{}),(self.e['native'],'frames',True),(self.e,'closeReason','raw')):
            old=target[key];target[key]=bad;self.rejected();target[key]=old
        self.d['files'].append(dict(self.d['files'][0]));self.rejected()
    def test_main_04_absence_and_old_reader_compatibility(self):
        import coopanion_failure as f
        old=copy.deepcopy(self.e);self.e.pop('mainReturn')
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_tick_delivery(self.g,self.r,self.d))
        self.e.update(old);self.assertIsNone(f._first_frame_detail_v2_tick_delivery(self.g,self.r,self.d))
        self.e.pop('mainReturn');self.e.pop('tickDelivery');self.assertIn('firstFrameDiagnostic',self.detail())
        FirstFrameBoundary.setUp(self);self.assertEqual(self.detail()['firstFrameDiagnostic']['schema'],1)
        self.e['mainReturn']={'schema':1,'observation':'NOT_OBSERVED'};self.rejected()

# Four synthetic-only transport methods. No filesystem, private imports, or candidate identity.
class TickTransportDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        MainReturnDiagnostic.setUp(self)
        self.main.update(site='TICK_TIMER',path='NONE')
        self.top={'observation':'OBSERVED','other':2,'seen':2,'reject':1,'pass':2,'cut':'TIMER','atCut':'D3'}
        self.child={'observation':'OBSERVED','step':'D2','pre':'D3','call':'D0','post':'RETURNED'}
        self.transport={'schema':1,'TOP':self.top,'CHILD':self.child};self.e['tickTransport']=self.transport
    def test_transport_01_all_finite_values_and_saturated_counts(self):
        import coopanion_failure as f
        for a in range(3):
            for b in range(3):
                self.top.update({'seen':min(2,a+b),'reject':a,'pass':b})
                for other in range(3):
                    self.top['other']=other;self.assertEqual(self.detail()['firstFrameDiagnostic']['tickTransport'],self.transport)
        for bucket in f.TICK_TRANSPORT_BUCKETS:
            self.top['atCut']=bucket
            for k in ('step','pre','call'):self.child[k]=bucket
            self.assertIn('firstFrameDiagnostic',self.detail())
        for post in ('NOT_ENTERED','ENTERED','RETURNED','U'):
            self.child.update(step='U',pre='U',call='U',post=post);self.assertIn('firstFrameDiagnostic',self.detail())
        for cut,site in [('TIMER','TICK_TIMER'),('FAIL','WINDOW_ERROR'),('SUCCESS',None)]:
            self.top['cut']=cut
            self.e['mainReturn']={'schema':1,'observation':'OBSERVED','site':site,'path':'NONE'} if site else {'schema':1,'observation':'NOT_OBSERVED'}
            self.assertIn('firstFrameDiagnostic',self.detail())
        self.transport.update(TOP={'observation':'NOT_OBSERVED'},CHILD={'observation':'NOT_OBSERVED'});self.assertIn('firstFrameDiagnostic',self.detail())
    def test_transport_02_exact_types_raw_extra_inconsistency_rejected(self):
        for target in (self.transport,self.top,self.child):
            target['raw']='NEVER/path/origin';self.rejected();del target['raw']
        for target,key,values in [(self.transport,'schema',[True,0,'1',None]),(self.top,'seen',[True,-1,3,1.0,'2',None]),(self.top,'cut',['RAW',None,[],True]),(self.top,'atCut',['PRE','raw',None,2]),(self.child,'step',['raw',None,2,True]),(self.child,'post',['raw',None,True])]:
            old=target[key]
            for value in values:target[key]=value;self.rejected()
            target[key]=old
        for seen,reject,passed in [(0,1,0),(1,1,1),(2,0,1),(0,2,2)]:
            self.top.update({'seen':seen,'reject':reject,'pass':passed});self.rejected()
        self.top.update({'seen':2,'reject':1,'pass':2})
        for post,step,pre,call in [('NOT_ENTERED','D0','D0','U'),('ENTERED','D0','D0','D0'),('U','D0','U','U')]:
            self.child.update(post=post,step=step,pre=pre,call=call);self.rejected()
        self.child.update(post='RETURNED',step='D0',pre='D0',call='D0')
        self.top['cut']='SUCCESS';self.rejected();self.top['cut']='FAIL';self.rejected();self.top['cut']='TIMER'
        self.e['mainReturn']['site']='WINDOW_ERROR';self.rejected()
        for value in (None,[],{},'raw',{'schema':1,'TOP':{'observation':'NOT_OBSERVED'}}):self.e['tickTransport']=value;self.rejected()
    def test_transport_03_complete_current_reader_and_source_still_required(self):
        for target,key in ((self.e,'sourceSHA256'),(self.binding,'sourceLockSHA256'),(self.d['files'][0],'sha256')):
            old=target[key];target[key]='f'*64;self.rejected();target[key]=old
        for key in self.e['fixtureSHA256']:
            old=self.e['fixtureSHA256'][key];self.e['fixtureSHA256'][key]='f'*64;self.rejected();self.e['fixtureSHA256'][key]=old
        for target,key,bad in ((self.e,'tickDelivery',{}),(self.e,'mainReturn',{}),(self.e['native'],'frames',True),(self.e,'closeReason','raw')):
            old=target[key];target[key]=bad;self.rejected();target[key]=old
        self.d['files'].append(dict(self.d['files'][0]));self.rejected()
    def test_transport_04_absence_old_reader_and_exact_projection(self):
        import coopanion_failure as f
        record=self.e.pop('tickTransport')
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_main_return(self.g,self.r,self.d))
        self.e['tickTransport']=record
        self.assertIsNone(f._first_frame_detail_v2_main_return(self.g,self.r,self.d))
        self.assertEqual(self.detail()['firstFrameDiagnostic']['mainReturn'],self.main)
        self.assertEqual(self.detail()['firstFrameDiagnostic']['tickDelivery'],self.tick)

# Four synthetic-only draw-entry methods; the original 89 assertions remain unchanged.
class WhaleDrawEntryDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        TickTransportDiagnostic.setUp(self)
        self.r['figures'][-1]['figureId']='whale'
        self.tick['CHILD']={'observation':'OBSERVED','phase':'STEP_ENTER','fault':'NONE'}
        self.draw={'schema':1,'CHILD':{'observation':'OBSERVED','phase':'DRAW_ENTER'}}
        self.e['whaleDrawEntry']=self.draw
    def test_draw_01_exact_projection_and_finite_states(self):
        for phase in ('STEP_ENTER','STEP_RETURN','LAYOUT_RETURN','LAYOUT_VALIDATED','EFFECTS_VALIDATED','FRAME_POSTED'):
            self.tick['CHILD']['phase']=phase
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleDrawEntry'],self.draw)
        self.draw['CHILD']={'observation':'NOT_OBSERVED'}
        for figure in ('coo','whale','claude-chan','gpt-chan','gemini-chan','grok-chan'):
            self.r['figures'][-1]['figureId']=figure
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleDrawEntry'],self.draw)
    def test_draw_02_exact_keys_types_and_values(self):
        for value in (None,[],{},'raw',{'schema':1}, {'schema':True,'CHILD':{'observation':'NOT_OBSERVED'}}):
            self.e['whaleDrawEntry']=value;self.rejected()
        self.e['whaleDrawEntry']=self.draw
        for target,key,values in ((self.draw,'schema',[True,0,2,1.0,'1',None]),(self.draw['CHILD'],'observation',[True,None,1,[], 'raw']),(self.draw['CHILD'],'phase',[True,None,1,[], 'STEP_ENTER'])):
            old=target[key]
            for value in values:target[key]=value;self.rejected()
            target[key]=old
        for target in (self.draw,self.draw['CHILD']):
            target['raw']='NEVER_EXPOSE';self.rejected();del target['raw']
        self.draw['CHILD']={'observation':'NOT_OBSERVED','phase':'DRAW_ENTER'};self.rejected()
    def test_draw_03_whale_phase_and_all_old_gates(self):
        for figure in ('coo','claude-chan','gpt-chan','gemini-chan','grok-chan'):
            self.r['figures'][-1]['figureId']=figure;self.rejected()
        self.r['figures'][-1]['figureId']='whale'
        self.tick['CHILD']={'observation':'NOT_OBSERVED'};self.rejected()
        self.tick['CHILD']={'observation':'OBSERVED','phase':'TICK_ACCEPTED','fault':'NONE'};self.rejected()
        self.tick['CHILD']['phase']='STEP_ENTER'
        for target,key in ((self.e,'sourceSHA256'),(self.binding,'sourceLockSHA256'),(self.d['files'][0],'sha256')):
            old=target[key];target[key]='f'*64;self.rejected();target[key]=old
        for key in self.e['fixtureSHA256']:
            old=self.e['fixtureSHA256'][key];self.e['fixtureSHA256'][key]='f'*64;self.rejected();self.e['fixtureSHA256'][key]=old
        for target,key,bad in ((self.e,'tickDelivery',{}),(self.e,'mainReturn',{}),(self.e,'tickTransport',{}),(self.e['native'],'frames',True),(self.e,'closeReason','raw')):
            old=target[key];target[key]=bad;self.rejected();target[key]=old
        self.binding['nonce']='drift';self.assertNotIn('firstFrameDiagnostic',self.detail())
        self.env['GITHUB_SHA']='f'*40;self.assertEqual(self.detail(),{})
    def test_draw_04_absence_schema1_and_old_reader_rejection(self):
        import coopanion_failure as f
        record=self.e.pop('whaleDrawEntry')
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_tick_transport(self.g,self.r,self.d))
        self.e['whaleDrawEntry']=record
        self.assertIsNone(f._first_frame_detail_v2_tick_transport(self.g,self.r,self.d))
        actual=self.detail()['firstFrameDiagnostic']
        for key in ('tickDelivery','mainReturn','tickTransport'):self.assertEqual(actual[key],self.e[key])
        FirstFrameBoundary.setUp(self)
        prior=self.detail()
        self.assertEqual(prior['firstFrameDiagnostic']['schema'],1)
        self.e['whaleDrawEntry']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}};self.rejected()

# Independent public-only optional projection tests; no filesystem or private input.
class BridgeNegativePostDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    def setUp(self):
        FirstFrameV2.setUp(self)
        self.r['category']='negative-post';self.e['phase']='BRIDGE_NEGATIVE'
        self.record={'schema':1,'negativeCase':0,'domainBucket':'WK','codeBucket':'JS_EXCEPTION'}
        self.r['bridgeNegativePost']=self.record
    def without_record(self):
        r=copy.deepcopy(self.r);r.pop('bridgeNegativePost',None)
        return safe_detail(self.g,r,self.d,self.env)
    def test_negative_01_all_cases_and_domain_code_pairs(self):
        for case in range(4):
            for domain,codes in (('WK',('UNKNOWN','PROCESS_TERMINATED','WEBVIEW_INVALIDATED','JS_EXCEPTION','RESULT_UNSUPPORTED','INVALID_FRAME_TARGET','JS_APP_BOUND_DOMAIN','OTHER_WK')),('OTHER',('NOT_WK',))):
                for code in codes:
                    self.record.update(negativeCase=case,domainBucket=domain,codeBucket=code)
                    expected=self.without_record();actual=self.detail()
                    self.assertEqual(actual['bridgeNegativePost'],self.record)
                    self.assertIsNot(actual['bridgeNegativePost'],self.record)
                    self.assertNotIn('bridgeNegativePost',actual['firstFrameDiagnostic'])
                    self.assertEqual({k:v for k,v in actual.items() if k!='bridgeNegativePost'},expected)
    def test_negative_02_malformed_drops_only_new_optional(self):
        good=copy.deepcopy(self.record)
        for key,values in {'schema':(True,False,1.0,'1',0,2,None,[]),'negativeCase':(True,False,0.0,'0',-1,4,None,[]),'domainBucket':(True,1,1.0,None,[],{},'raw/path','wk',''),'codeBucket':(True,1,1.0,None,[],{},'raw/path','NOT_WK','')}.items():
            for value in values:
                self.record.clear();self.record.update(good);self.record[key]=value
                self.assertEqual(self.detail(),self.without_record())
                self.assertIn('firstFrameDiagnostic',self.detail())
                self.assertEqual(self.detail()['runtimeCategory'],'negative-post')
        for value in (None,[],True,1,1.0,'raw',{},dict(good,raw='NEVER_EXPOSE'),dict(good,domain='WKErrorDomain'),dict(good,code=4),dict(good,description='SECRET'),dict(good,userInfo={}),dict(good,domainBucket='OTHER'),dict(good,domainBucket='OTHER',codeBucket='OTHER_WK')):
            self.r['bridgeNegativePost']=value
            self.assertEqual(self.detail(),self.without_record())
            self.assertIn('firstFrameDiagnostic',self.detail())
        for key in good:
            value=dict(good);del value[key];self.r['bridgeNegativePost']=value
            self.assertEqual(self.detail(),self.without_record())
        class ExplodingDict(dict):
            def __iter__(self):raise AssertionError('malicious optional must not mask first')
        self.r['bridgeNegativePost']=ExplodingDict(good)
        self.assertEqual(self.detail(),self.without_record())
        self.assertIn('firstFrameDiagnostic',self.detail())
    def test_negative_03_absence_preserves_old_output_bytes(self):
        import json
        from coopanion_failure import first_frame_detail
        for setup in (FirstFrameBoundary.setUp,FirstFrameV2.setUp,TickDeliveryDiagnostic.setUp,MainReturnDiagnostic.setUp,TickTransportDiagnostic.setUp,WhaleDrawEntryDiagnostic.setUp):
            setup(self)
            self.r['category']='negative-post';self.r.pop('bridgeNegativePost',None)
            first=first_frame_detail(self.g,self.r,self.d)
            self.assertIsNotNone(first)
            expected={'apple_phase':'RUNTIME_VALIDATE','apple_category':'WK_GATE_FAILED','firstFrameDiagnostic':first,'runtimeCategory':'negative-post','figureId':self.r['figures'][-1]['figureId'],'framesObserved':len(self.r['figures'][-1]['frameSequences'])}
            self.assertEqual(json.dumps(self.detail(),separators=(',',':')).encode(),json.dumps(expected,separators=(',',':')).encode())
    def test_negative_04_complete_old_scope_identity_and_manifest_required(self):
        for phase in FIRST_FRAME_PHASES-{'BRIDGE_NEGATIVE'}:
            self.e['phase']=phase;self.assertNotIn('bridgeNegativePost',self.detail())
            self.assertIn('firstFrameDiagnostic',self.detail())
        self.e['phase']='BRIDGE_NEGATIVE'
        targets=[(self.g['failure'],'phase','SIMULATOR_RUN'),(self.g['failure'],'category','SUBPROCESS'),(self.r,'status','PASS_SCOPED'),(self.r,'category','stage-timeout'),(self.e,'schema',True),(self.e,'schema',3),(self.e,'sourceSHA256','f'*64),(self.binding,'sourceLockSHA256','f'*64),(self.e['native'],'frames',True)]
        targets += [(self.e['fixtureSHA256'],k,'f'*64) for k in self.e['fixtureSHA256']]
        targets += [(self.d['files'][i],'sha256','f'*64) for i in range(len(self.d['files']))]
        targets += [(self.binding,k,'drift') for k in ('sourceCommit','builderCommit','runId','nonce','filesSHA256','catalogSHA256')]
        targets += [(self.env,'GITHUB_SHA','f'*40),(self.env,'GITHUB_RUN_ID','2')]
        for target,key,bad in targets:
            old=target[key];target[key]=bad
            self.assertNotIn('bridgeNegativePost',self.detail())
            self.assertEqual(self.detail(),self.without_record())
            target[key]=old
        for row in list(self.d['files']):
            self.d['files'].append(dict(row));self.assertNotIn('bridgeNegativePost',self.detail());self.d['files'].pop()
        self.r['binding']=dict(self.binding,nonce='drift');self.assertNotIn('bridgeNegativePost',self.detail());self.r['binding']=self.binding
        for value in (None,[],{},dict(self.e,raw='SECRET')):
            self.r['firstFrameDiagnostic']=value;self.assertNotIn('bridgeNegativePost',self.detail())
        FirstFrameBoundary.setUp(self)
        self.r.update(category='negative-post',bridgeNegativePost=dict(self.record));self.e['phase']='BRIDGE_NEGATIVE'
        self.assertIn('firstFrameDiagnostic',self.detail());self.assertNotIn('bridgeNegativePost',self.detail())

# Four independent synthetic draw-span methods; no private tree, environment or file input.
class WhaleDrawSpanDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        WhaleDrawEntryDiagnostic.setUp(self)
        self.tick['CHILD']={'observation':'OBSERVED','phase':'FRAME_POSTED','fault':'NONE'}
        self.span={'schema':1,'CHILD':{'observation':'OBSERVED','outcome':'R','before':'D0','inside':'D4','after':'D0'}}
        self.e['whaleDrawSpan']=self.span
    def test_span_01_finite_projection_outcomes_and_not_observed(self):
        child=self.span['CHILD']
        for key in ('before','inside','after'):
            for value in ('U','D0','D1','D2','D3','D4'):
                child[key]=value;self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleDrawSpan'],self.span)
        for outcome in ('E','R','T'):
            self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT')
            child.update(outcome=outcome,before='D1',inside='U' if outcome=='E' else 'D4',after='U')
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleDrawSpan'],self.span)
        self.span['CHILD']={'observation':'NOT_OBSERVED'}
        self.e['whaleDrawEntry']['CHILD']={'observation':'NOT_OBSERVED'}
        self.tick['CHILD']={'observation':'NOT_OBSERVED'};self.transport['CHILD']={'observation':'NOT_OBSERVED'}
        self.r['figures'][-1]['figureId']='coo'
        self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleDrawSpan'],self.span)
    def test_span_02_exact_keys_types_pairing_and_scope(self):
        good=copy.deepcopy(self.span)
        for key,values in {'schema':(True,False,0,2,1.0,'1',None,[])}.items():
            for value in values:self.e['whaleDrawSpan']=dict(good,**{key:value});self.rejected()
        for key in ('observation','outcome','before','inside','after'):
            for value in (True,1,1.0,None,[],{},'raw/path'):
                record=copy.deepcopy(good);record['CHILD'][key]=value;self.e['whaleDrawSpan']=record;self.rejected()
        for record in (None,[],{},'raw',dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':{'observation':'NOT_OBSERVED','inside':'U'}}):
            self.e['whaleDrawSpan']=record;self.rejected()
        for outcome,inside,after in [('E','D0','U'),('E','U','D0'),('T','D0','D0'),('T','U','U'),('E','U','U')]:
            record=copy.deepcopy(good);record['CHILD'].update(outcome=outcome,inside=inside,after=after);self.e['whaleDrawSpan']=record;self.rejected()
        self.e['whaleDrawSpan']=copy.deepcopy(good);self.e['whaleDrawSpan']['CHILD']['rawms']=3500;self.rejected()
        self.e['whaleDrawSpan']=copy.deepcopy(good)
        for figure in ('coo','claude-chan','gpt-chan','gemini-chan','grok-chan'):
            self.r['figures'][-1]['figureId']=figure;self.rejected()
        self.r['figures'][-1]['figureId']='whale'
        for child in ({'observation':'NOT_OBSERVED'},{'observation':'OBSERVED','phase':'STEP_RETURN','fault':'NONE'}):
            self.tick['CHILD']=child;self.rejected()
        self.tick['CHILD']={'observation':'OBSERVED','phase':'FRAME_POSTED','fault':'NONE'}
        self.transport['CHILD']={'observation':'NOT_OBSERVED'};self.rejected()
    def test_span_03_full_old_identity_and_manifest_gates(self):
        targets=[(self.e,'sourceSHA256','f'*64),(self.binding,'sourceLockSHA256','f'*64),(self.e,'schema',1),(self.e,'tickDelivery',{}),(self.e,'mainReturn',{}),(self.e,'tickTransport',{}),(self.e,'whaleDrawEntry',{}),(self.e['native'],'frames',True),(self.e,'closeReason','raw'),(self.e,'cache',{})]
        targets += [(self.e['fixtureSHA256'],k,'f'*64) for k in self.e['fixtureSHA256']]
        targets += [(row,'sha256','f'*64) for row in self.d['files']]
        for target,key,bad in targets:
            old=target[key];target[key]=bad;self.rejected();target[key]=old
        self.d['files'].append(dict(self.d['files'][0]));self.rejected();self.d['files'].pop()
        self.env['GITHUB_SHA']='f'*40;self.assertEqual(self.detail(),{})
    def test_span_04_absence_old_reader_and_negative_optional_unchanged(self):
        import coopanion_failure as f
        record=self.e.pop('whaleDrawSpan')
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_draw_span(self.g,self.r,self.d))
        prior=self.detail();self.e['whaleDrawSpan']=record
        self.assertIsNone(f._first_frame_detail_v2_before_draw_span(self.g,self.r,self.d))
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whaleDrawSpan');self.assertEqual(actual,prior)
        for name in ('test_negative_01_all_cases_and_domain_code_pairs','test_negative_02_malformed_drops_only_new_optional','test_negative_03_absence_preserves_old_output_bytes','test_negative_04_complete_old_scope_identity_and_manifest_required'):
            method=getattr(BridgeNegativePostDiagnostic,name)
            case=BridgeNegativePostDiagnostic(name);case.setUp();method(case)
        FirstFrameBoundary.setUp(self);prior=self.detail()
        self.e['whaleDrawSpan']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}};self.rejected()
        self.e.pop('whaleDrawSpan');self.assertEqual(self.detail(),prior)

# Four PNG-only synthetic methods; no private source or environment dependency.
class WhaleRasterCallDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    rejected=FirstFrameBoundary.rejected
    baseline=FirstFrameBoundary.baseline
    def setUp(self):
        WhaleDrawSpanDiagnostic.setUp(self)
        self.raster={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        self.e['whaleRasterCall']=self.raster
    def test_png_01_finite_projection_and_independent_exit(self):
        for span in ('U','D0','D1','D2','D3','D4'):
            self.raster['CHILD']['span']=span
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleRasterCall'],self.raster)
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT')
        self.span['CHILD'].update(outcome='T',after='U')
        for exit in ('R','T'):
            self.raster['CHILD']['exit']=exit
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleRasterCall'],self.raster)
        self.e['whaleRasterCall']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
        self.span['CHILD']={'observation':'NOT_OBSERVED'}
        self.e['whaleDrawEntry']['CHILD']={'observation':'NOT_OBSERVED'}
        self.r['figures'][-1]['figureId']='coo'
        self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleRasterCall'],self.e['whaleRasterCall'])
    def test_png_02_strict_keys_types_and_terminal(self):
        good=copy.deepcopy(self.raster)
        for key,values in {'schema':(True,1.0,0,2,'1',None)}.items():
            for value in values:self.e['whaleRasterCall']=dict(good,**{key:value});self.rejected()
        for key in ('observation','exit','span'):
            for value in (None,True,1,1.0,[],{},'raw'):
                bad=copy.deepcopy(good);bad['CHILD'][key]=value;self.e['whaleRasterCall']=bad;self.rejected()
        for bad in (None,[],{},dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':dict(good['CHILD'],rawms=3)}, {'schema':1,'CHILD':{'observation':'NOT_OBSERVED','span':'U'}}):
            self.e['whaleRasterCall']=bad;self.rejected()
        self.e['whaleRasterCall']=good
        good['CHILD']['exit']='T';self.rejected();good['CHILD']['exit']='R'
        self.tick['CHILD'].update(phase='STEP_RETURN',fault='NONE');self.rejected()
    def test_png_03_complete_old_reader_required(self):
        targets=[(self.e,'sourceSHA256','f'*64),(self.binding,'sourceLockSHA256','f'*64),(self.e,'schema',1),(self.e,'tickDelivery',{}),(self.e,'mainReturn',{}),(self.e,'tickTransport',{}),(self.e,'whaleDrawEntry',{}),(self.e,'whaleDrawSpan',{}),(self.e['native'],'frames',True),(self.e,'cache',{}),(self.e,'closeReason','raw')]
        targets += [(row,'sha256','f'*64) for row in self.d['files']]
        targets += [(self.e['fixtureSHA256'],key,'f'*64) for key in self.e['fixtureSHA256']]
        for target,key,value in targets:
            prior=target[key];target[key]=value;self.rejected();target[key]=prior
        for key in ('tickDelivery','tickTransport','whaleDrawSpan'):
            prior=self.e[key]['CHILD'];self.e[key]['CHILD']={'observation':'NOT_OBSERVED'};self.rejected();self.e[key]['CHILD']=prior
        self.r['figures'][-1]['figureId']='coo';self.rejected()
        self.r['figures'][-1]['figureId']='whale';self.env['GITHUB_SHA']='f'*40;self.assertEqual(self.detail(),{})
    def test_png_04_absence_old_bytes_and_bad_optional_still_failure(self):
        import coopanion_failure as f
        record=self.e.pop('whaleRasterCall');prior=self.detail()
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_raster_call(self.g,self.r,self.d))
        self.e['whaleRasterCall']=record
        self.assertIsNone(f._first_frame_detail_v2_before_raster_call(self.g,self.r,self.d))
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whaleRasterCall');self.assertEqual(actual,prior)
        self.e['whaleRasterCall']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'URL'}}
        bad=self.detail();self.assertNotIn('firstFrameDiagnostic',bad)
        self.assertEqual(bad['apple_category'],'WK_GATE_FAILED');self.assertEqual(bad['runtimeCategory'],self.r['category'])
        FirstFrameBoundary.setUp(self);prior=self.detail()
        self.e['whaleRasterCall']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}};self.rejected()
        self.e.pop('whaleRasterCall');self.assertEqual(self.detail(),prior)

# Four context-attempt-only methods; inherited fixtures are public synthetic data.
class WhaleContextAttemptDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    setUp=WhaleRasterCallDiagnostic.setUp
    def test_context_01_twelve_codes_and_independent_optionals(self):
        self.e.pop('whaleRasterCall');self.e.pop('whaleDrawEntry')
        for exit in ('R','T'):
            self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT')
            self.span['CHILD'].update(outcome='T',after='U')
            for span in ('U','D0','D1','D2','D3','D4'):
                record={'schema':1,'CHILD':{'observation':'OBSERVED','exit':exit,'span':span}}
                self.e['whaleContextAttempt']=record
                self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleContextAttempt'],record)
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
        self.span['CHILD']={'observation':'NOT_OBSERVED'};self.r['figures'][-1]['figureId']='coo'
        self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleContextAttempt'],self.e['whaleContextAttempt'])
    def test_context_02_exact_keys_types_and_schema(self):
        good={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D1'}}
        for schema in (True,False,1.0,0,2,'1',None):
            self.e['whaleContextAttempt']=dict(good,schema=schema);self.rejected()
        for key in ('observation','exit','span'):
            for v in (None,True,1,1.0,[],{},'raw','RD1'):
                bad=copy.deepcopy(good);bad['CHILD'][key]=v;self.e['whaleContextAttempt']=bad;self.rejected()
        for bad in (None,[],{},dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':dict(good['CHILD'],rawms=1)},{'schema':1,'CHILD':{'observation':'NOT_OBSERVED','exit':'R'}}):
            self.e['whaleContextAttempt']=bad;self.rejected()
        FirstFrameBoundary.setUp(self);self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}};self.rejected()
    def test_context_03_complete_old_chain_and_cross_fields(self):
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        targets=[(self.e,'sourceSHA256','f'*64),(self.e,'whaleRasterCall',{}),(self.e,'whaleDrawSpan',{}),(self.e,'tickDelivery',{}),(self.e,'tickTransport',{}),(self.e,'mainReturn',{}),(self.e,'whaleDrawEntry',{}),(self.e,'schema',1),(self.e['native'],'frames',True)]
        targets += [(row,'sha256','f'*64) for row in self.d['files']]
        for target,key,value in targets:
            prior=target[key];target[key]=value;self.rejected();target[key]=prior
        for key in ('tickDelivery','tickTransport','whaleDrawSpan'):
            prior=self.e[key]['CHILD'];self.e[key]['CHILD']={'observation':'NOT_OBSERVED'};self.rejected();self.e[key]['CHILD']=prior
        self.e['whaleContextAttempt']['CHILD']['exit']='T';self.rejected()
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT');self.rejected()
        self.span['CHILD'].update(outcome='T',after='U')
        self.assertIn('whaleContextAttempt',self.detail()['firstFrameDiagnostic'])
        self.e['whaleContextAttempt']['CHILD']['exit']='R'
        self.assertIn('whaleContextAttempt',self.detail()['firstFrameDiagnostic'])
        self.tick['CHILD'].update(phase='STEP_RETURN',fault='NONE');self.rejected()
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT');self.r['figures'][-1]['figureId']='coo';self.rejected()
    def test_context_04_absence_png_priority_and_bounded_failure(self):
        import coopanion_failure as f
        prior=self.detail()
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_context_attempt(self.g,self.r,self.d))
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whaleContextAttempt');self.assertEqual(actual,prior)
        self.assertIsNone(f._first_frame_detail_v2_before_context_attempt(self.g,self.r,self.d))
        self.e['whaleContextAttempt']['CHILD']['span']='URL'
        self.rejected();bad=self.detail();self.assertEqual(bad['apple_category'],'WK_GATE_FAILED');self.assertEqual(bad['runtimeCategory'],'stage-timeout')
        self.e.pop('whaleContextAttempt');self.assertEqual(self.detail(),prior)

# Pure synthetic public fixtures: no private imports, files, or historical identity.
class WhaleTexImageCallsDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    setUp=WhaleRasterCallDiagnostic.setUp
    def test_tex_01_buckets_and_independent_optional_gates(self):
        self.tex={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}};self.e['whaleTexImageCalls']=self.tex
        self.e.pop('whaleRasterCall');self.e.pop('whaleDrawEntry')
        self.e['phase']='COMMAND';self.e['native']['frames']=9
        for span in ('U','D0','D1','D2','D3','D4'):
            self.tex['CHILD']['span']=span
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleTexImageCalls'],self.tex)
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT');self.span['CHILD'].update(outcome='T',after='U')
        self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleTexImageCalls'],self.tex)
        self.tex['CHILD']={'observation':'NOT_OBSERVED'};self.span['CHILD']={'observation':'NOT_OBSERVED'};self.r['figures'][-1]['figureId']='coo'
        self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleTexImageCalls'],self.tex)
    def test_tex_02_strict_schema_keys_types_null_and_no_raw(self):
        self.tex={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}};self.e['whaleTexImageCalls']=self.tex
        good=copy.deepcopy(self.tex)
        for schema in (True,False,1.0,0,2,'1',None):
            self.e['whaleTexImageCalls']=dict(good,schema=schema);self.rejected()
        for key in ('observation','span'):
            for value in (None,True,1,1.0,[],{},'raw','RD0','D5'):
                bad=copy.deepcopy(good);bad['CHILD'][key]=value;self.e['whaleTexImageCalls']=bad;self.rejected()
        for bad in (None,[],{},dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':dict(good['CHILD'],exit='R')},{'schema':1,'CHILD':dict(good['CHILD'],count=1)},{'schema':1,'CHILD':dict(good['CHILD'],rawms=1)},{'schema':1,'CHILD':{'observation':'NOT_OBSERVED','span':'U'}}):
            self.e['whaleTexImageCalls']=bad;self.rejected()
    def test_tex_03_entire_old_chain_and_terminal_required(self):
        self.tex={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}};self.e['whaleTexImageCalls']=self.tex
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        targets=[(self.e,'sourceSHA256','f'*64),(self.e,'schema',1),(self.e,'whaleContextAttempt',{}),(self.e,'whaleRasterCall',{}),(self.e,'whaleDrawSpan',{}),(self.e,'tickDelivery',{}),(self.e,'tickTransport',{}),(self.e,'mainReturn',{}),(self.e,'whaleDrawEntry',{}),(self.e['native'],'frames',True)]
        targets += [(r,'sha256','f'*64) for r in self.d['files']]
        for target,key,value in targets:
            old=target[key];target[key]=value;self.rejected();target[key]=old
        for key in ('tickDelivery','tickTransport','whaleDrawSpan'):
            old=self.e[key]['CHILD'];self.e[key]['CHILD']={'observation':'NOT_OBSERVED'};self.rejected();self.e[key]['CHILD']=old
        self.tick['CHILD'].update(phase='STEP_RETURN',fault='NONE');self.rejected()
        self.tick['CHILD'].update(phase='FRAME_POSTED',fault='NONE');self.r['figures'][-1]['figureId']='coo';self.rejected()
    def test_tex_04_prefix_identity_and_four_void_preservation(self):
        self.tex={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}};self.e['whaleTexImageCalls']=self.tex
        import coopanion_failure as f
        record=self.e.pop('whaleTexImageCalls');prior=self.detail()
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_tex_image_calls(self.g,self.r,self.d))
        self.e['whaleTexImageCalls']=record
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whaleTexImageCalls');self.assertEqual(actual,prior)
        self.e['whaleTexImageCalls']=None;self.rejected()
        for case in range(4):
            BridgeNegativePostDiagnostic.setUp(self);self.record['negativeCase']=case;self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
            prior=self.detail();self.assertIn('firstFrameDiagnostic',prior);self.assertEqual(prior['bridgeNegativePost'],self.record)
            self.assertEqual(f._first_frame_detail_v2_before_tex_image_calls(self.g,dict(self.r,firstFrameDiagnostic={k:v for k,v in self.e.items() if k!='whaleTexImageCalls'}),self.d),{k:v for k,v in prior['firstFrameDiagnostic'].items() if k!='whaleTexImageCalls'})

# Four new public-only methods; synthetic identities, no private imports.
class WhalePreUploadSpanDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    setUp=WhaleRasterCallDiagnostic.setUp
    def test_preupload_01_buckets_and_minimal_independent_gates(self):
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}}
        self.e['whalePreUploadSpan']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D2'}}
        self.e.pop('whaleRasterCall');self.e.pop('whaleDrawEntry')
        self.e['phase']='COMMAND';self.e['native']['frames']=7
        for bucket in ('U','D0','D1','D2','D3','D4'):
            self.e['whalePreUploadSpan']['CHILD']['span']=bucket
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whalePreUploadSpan'],self.e['whalePreUploadSpan'])
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT');self.span['CHILD'].update(outcome='T',after='U')
        self.assertIn('whalePreUploadSpan',self.detail()['firstFrameDiagnostic'])
        old=self.e.pop('whaleTexImageCalls');self.rejected();self.e['whaleTexImageCalls']=old
        self.e['whaleTexImageCalls']['CHILD']={'observation':'NOT_OBSERVED'};self.rejected()
        self.e['whalePreUploadSpan']['CHILD']={'observation':'NOT_OBSERVED'}
        self.assertIn('whalePreUploadSpan',self.detail()['firstFrameDiagnostic'])
    def test_preupload_02_exact_schema_types_enums_and_keys(self):
        good={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D0'}}
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'U'}}
        for schema in (True,False,1.0,0,2,'1',None):
            self.e['whalePreUploadSpan']=dict(good,schema=schema);self.rejected()
        for key in ('observation','span'):
            for value in (None,True,1,1.0,[],{},'RD0','D5','URL'):
                bad=copy.deepcopy(good);bad['CHILD'][key]=value;self.e['whalePreUploadSpan']=bad;self.rejected()
        for bad in (None,[],{},dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':dict(good['CHILD'],exit='R')},{'schema':1,'CHILD':dict(good['CHILD'],rawms=1)},{'schema':1,'CHILD':{'observation':'NOT_OBSERVED','span':'U'}}):
            self.e['whalePreUploadSpan']=bad;self.rejected()
    def test_preupload_03_complete_old_reader_and_terminal_cross_gates(self):
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}}
        self.e['whalePreUploadSpan']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D4'}}
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        targets=[(self.e,'sourceSHA256','f'*64),(self.e,'schema',1),(self.e,'whaleTexImageCalls',{}),(self.e,'whaleContextAttempt',{}),(self.e,'whaleRasterCall',{}),(self.e,'whaleDrawSpan',{}),(self.e,'tickDelivery',{}),(self.e,'tickTransport',{}),(self.e,'mainReturn',{}),(self.e,'whaleDrawEntry',{}),(self.e['native'],'frames',True)]
        targets += [(r,'sha256','f'*64) for r in self.d['files']]
        for target,key,value in targets:
            old=target[key];target[key]=value;self.rejected();target[key]=old
        for key in ('tickDelivery','tickTransport','whaleDrawSpan'):
            old=self.e[key]['CHILD'];self.e[key]['CHILD']={'observation':'NOT_OBSERVED'};self.rejected();self.e[key]['CHILD']=old
        self.tick['CHILD'].update(phase='STEP_RETURN',fault='NONE');self.rejected()
        self.tick['CHILD'].update(phase='FRAME_POSTED',fault='NONE');self.r['figures'][-1]['figureId']='coo';self.rejected()
    def test_preupload_04_absence_old_bytes_and_four_negative_cases(self):
        import coopanion_failure as f
        prior=self.detail()
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_pre_upload_span(self.g,self.r,self.d))
        self.e['whalePreUploadSpan']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whalePreUploadSpan');self.assertEqual(actual,prior)
        self.e['whalePreUploadSpan']=None;self.rejected()
        for case in range(4):
            BridgeNegativePostDiagnostic.setUp(self);self.record['negativeCase']=case
            self.e['whalePreUploadSpan']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
            actual=self.detail();self.assertEqual(actual['bridgeNegativePost'],self.record)
            self.assertIn('firstFrameDiagnostic',actual)
            old=dict(self.e);old.pop('whalePreUploadSpan')
            self.assertEqual(f._first_frame_detail_v2_before_pre_upload_span(self.g,dict(self.r,firstFrameDiagnostic=old),self.d),{k:v for k,v in actual['firstFrameDiagnostic'].items() if k!='whalePreUploadSpan'})

class WhaleShaderBuildCallsDiagnostic(unittest.TestCase):
    detail=FirstFrameBoundary.detail
    baseline=FirstFrameBoundary.baseline
    rejected=FirstFrameBoundary.rejected
    def setUp(self):
        WhaleRasterCallDiagnostic.setUp(self)
        self.e['whalePreUploadSpan']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D2'}}
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}}
    def test_shaderbuild_01_buckets_and_minimal_independent_gates(self):
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}}
        self.e['whaleShaderBuildCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D2'}}
        self.e.pop('whaleRasterCall');self.e.pop('whaleDrawEntry')
        self.e['phase']='COMMAND';self.e['native']['frames']=7
        for bucket in ('U','D0','D1','D2','D3','D4'):
            self.e['whaleShaderBuildCalls']['CHILD']['span']=bucket
            self.assertEqual(self.detail()['firstFrameDiagnostic']['whaleShaderBuildCalls'],self.e['whaleShaderBuildCalls'])
        self.tick['CHILD'].update(phase='STEP_ENTER',fault='CAUGHT');self.span['CHILD'].update(outcome='T',after='U')
        self.assertIn('whaleShaderBuildCalls',self.detail()['firstFrameDiagnostic'])
        old=self.e.pop('whaleTexImageCalls');self.rejected();self.e['whaleTexImageCalls']=old
        self.e['whaleTexImageCalls']['CHILD']={'observation':'NOT_OBSERVED'};self.rejected()
        self.e['whaleTexImageCalls']=old
        pre=self.e.pop('whalePreUploadSpan');self.rejected();self.e['whalePreUploadSpan']=pre
        self.e['whalePreUploadSpan']['CHILD']={'observation':'NOT_OBSERVED'};self.rejected()
        self.e['whaleShaderBuildCalls']['CHILD']={'observation':'NOT_OBSERVED'}
        self.assertIn('whaleShaderBuildCalls',self.detail()['firstFrameDiagnostic'])
    def test_shaderbuild_02_exact_schema_types_enums_and_keys(self):
        good={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D0'}}
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'U'}}
        for schema in (True,False,1.0,0,2,'1',None):
            self.e['whaleShaderBuildCalls']=dict(good,schema=schema);self.rejected()
        for key in ('observation','span'):
            for value in (None,True,1,1.0,[],{},'RD0','D5','URL'):
                bad=copy.deepcopy(good);bad['CHILD'][key]=value;self.e['whaleShaderBuildCalls']=bad;self.rejected()
        for bad in (None,[],{},dict(good,TOP={}),dict(good,raw='SECRET'),{'schema':1,'CHILD':dict(good['CHILD'],exit='R')},{'schema':1,'CHILD':dict(good['CHILD'],rawms=1)},{'schema':1,'CHILD':{'observation':'NOT_OBSERVED','span':'U'}}):
            self.e['whaleShaderBuildCalls']=bad;self.rejected()
    def test_shaderbuild_03_complete_old_reader_and_terminal_cross_gates(self):
        self.e['whaleTexImageCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D1'}}
        self.e['whaleShaderBuildCalls']={'schema':1,'CHILD':{'observation':'OBSERVED','span':'D4'}}
        self.e['whaleContextAttempt']={'schema':1,'CHILD':{'observation':'OBSERVED','exit':'R','span':'D0'}}
        targets=[(self.e,'sourceSHA256','f'*64),(self.e,'schema',1),(self.e,'whaleTexImageCalls',{}),(self.e,'whalePreUploadSpan',{}),(self.e,'whaleContextAttempt',{}),(self.e,'whaleRasterCall',{}),(self.e,'whaleDrawSpan',{}),(self.e,'tickDelivery',{}),(self.e,'tickTransport',{}),(self.e,'mainReturn',{}),(self.e,'whaleDrawEntry',{}),(self.e['native'],'frames',True)]
        targets += [(r,'sha256','f'*64) for r in self.d['files']]
        for target,key,value in targets:
            old=target[key];target[key]=value;self.rejected();target[key]=old
        for key in ('tickDelivery','tickTransport','whaleDrawSpan'):
            old=self.e[key]['CHILD'];self.e[key]['CHILD']={'observation':'NOT_OBSERVED'};self.rejected();self.e[key]['CHILD']=old
        self.tick['CHILD'].update(phase='STEP_RETURN',fault='NONE');self.rejected()
        self.tick['CHILD'].update(phase='FRAME_POSTED',fault='NONE');self.r['figures'][-1]['figureId']='coo';self.rejected()
    def test_shaderbuild_04_absence_old_bytes_and_four_negative_cases(self):
        import coopanion_failure as f
        prior=self.detail()
        self.assertEqual(f.first_frame_detail_v2(self.g,self.r,self.d),f._first_frame_detail_v2_before_shader_build_calls(self.g,self.r,self.d))
        self.e['whaleShaderBuildCalls']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
        actual=self.detail();actual['firstFrameDiagnostic'].pop('whaleShaderBuildCalls');self.assertEqual(actual,prior)
        self.e['whaleShaderBuildCalls']=None;self.rejected()
        for case in range(4):
            BridgeNegativePostDiagnostic.setUp(self);self.record['negativeCase']=case
            self.e['whaleShaderBuildCalls']={'schema':1,'CHILD':{'observation':'NOT_OBSERVED'}}
            actual=self.detail();self.assertEqual(actual['bridgeNegativePost'],self.record)
            self.assertIn('firstFrameDiagnostic',actual)
            old=dict(self.e);old.pop('whaleShaderBuildCalls')
            self.assertEqual(f._first_frame_detail_v2_before_shader_build_calls(self.g,dict(self.r,firstFrameDiagnostic=old),self.d),{k:v for k,v in actual['firstFrameDiagnostic'].items() if k!='whaleShaderBuildCalls'})

if __name__=='__main__':unittest.main(verbosity=2)
