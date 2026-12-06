"""Eight focused public-only tests; real Python child processes, no Apple/network.
Run in clean CI defaults; EXEC_BOUNDARY_TEST_ROOT optionally confines local fixtures.
"""
import copy, hashlib, json, os, pathlib, subprocess, sys, tempfile, types, unittest
from unittest.mock import patch
import coopanion_channel as c
REAL_RUN = subprocess.run
SENTINEL = 'RAW_SENTINEL_NEVER_EXPORT_url_path_credentials'
UDID = '00000000-0000-0000-0000-000000000001'
FAKE = r'''
import json, pathlib, sys, time
p=pathlib.Path(__file__).resolve()
gate=p.name=='apple_gate.py'
root=p.parents[2] if gate else p.parent.parent
cfg=json.loads((root/'config.json').read_text())
stage='PRIVATE_INVOKE' if gate else {'list':'SIM_LIST','create':'SIM_CREATE','boot':'SIM_BOOT','bootstatus':'SIM_BOOTSTATUS','shutdown':'SIM_SHUTDOWN','delete':'SIM_DELETE'}[sys.argv[2]]
sys.stderr.write('RAW_SENTINEL_NEVER_EXPORT_url_path_credentials\n')
mode=cfg.get(stage,'OK')
if gate:
    out=root/'out'; (out/'runtime').mkdir(parents=True,exist_ok=True); (out/'native').mkdir(exist_ok=True)
    (out/'receipt.json').write_text(json.dumps({'executionBoundary':{'raw':'RAW_SENTINEL_NEVER_EXPORT_url_path_credentials'}}))
    (out/'runtime/receipt.json').write_text('{}')
    for name in ('PetDFYCoopanion-arm64.dylib','PetDFYCoopanion-arm64e.dylib'):
        (out/'native'/name).write_bytes(bytes.fromhex('cffaedfe')+b'synthetic')
if mode=='TIMEOUT': time.sleep(5)
if mode=='EXIT_NONZERO': sys.exit(23)
if mode=='BAD': sys.stdout.write('RAW_SENTINEL_NEVER_EXPORT_url_path_credentials'); sys.exit(0)
if mode=='OVERSIZE': sys.stdout.write('X'*1048576); sys.exit(0)
if stage=='SIM_LIST': print(json.dumps({'runtimes':[{'isAvailable':True,'identifier':'com.apple.CoreSimulator.SimRuntime.iOS-99-0'}]}))
if stage=='SIM_CREATE': print('00000000-0000-0000-0000-000000000001')
'''

class ExecutionBoundary(unittest.TestCase):
    def fixture(self, cfg=None):
        # Only the harness retains named temporary directories (delete=False policy).
        p=pathlib.Path(tempfile.mkdtemp(prefix='case-',dir=os.environ.get('EXEC_BOUNDARY_TEST_ROOT')))
        (p/'bin').mkdir(); (p/'source/build-tools').mkdir(parents=True)
        script='#!'+sys.executable+'\n'+FAKE
        (p/'bin/xcrun').write_text(script); (p/'bin/xcrun').chmod(0o700)
        (p/'source/build-tools/apple_gate.py').write_text(script)
        (p/'config.json').write_text(json.dumps(cfg or {}))
        d={'source_sha':'a'*40,'nonce':'c'*64,'files':[], 'support':[], 'files_sha256':'d'*64,'catalog_sha256':'e'*64}
        lock=p/'lock.json'; lock.write_bytes(c.encoded(d))
        env={'PATH':str(p/'bin')+os.pathsep+os.environ.get('PATH',''), 'HOME':str(p), 'RUNNER_TEMP':str(p),
             'GITHUB_REPOSITORY':'taikulayyds/Dafeiyu-Pet-build','GITHUB_REF':c.BRANCH,'GITHUB_EVENT_NAME':'workflow_dispatch',
             # Execute step intentionally has no fetch-only SOURCE_* environment.
             'GITHUB_SHA':'b'*40,'GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','ACTIONS_RUNTIME_TOKEN':SENTINEL}
        calls=[]
        def run(args,**kw):
            stage='PRIVATE_INVOKE' if args[0]==sys.executable else {'list':'SIM_LIST','create':'SIM_CREATE','boot':'SIM_BOOT','bootstatus':'SIM_BOOTSTATUS','shutdown':'SIM_SHUTDOWN','delete':'SIM_DELETE'}[args[2]]
            calls.append((stage,kw['timeout']))
            self.assertNotEqual(kw['stdout'],subprocess.PIPE); self.assertNotEqual(kw['stderr'],subprocess.PIPE)
            self.assertNotIn('ACTIONS_RUNTIME_TOKEN',kw['env']); self.assertNotIn('GH_TOKEN',kw['env'])
            mode=(cfg or {}).get(stage,'OK')
            actual=dict(kw); actual['timeout']=0.08 if mode=='TIMEOUT' else 4
            if mode=='SPAWN': args=[str(p/'absent-executable')]
            result=REAL_RUN(args,**actual)
            if mode=='BOOL': result.returncode=False
            return result
        return p,d,lock,env,calls,run

    def context(self, fx):
        p,d,lock,env,calls,run=fx
        stack=__import__('contextlib').ExitStack()
        stack.enter_context(patch.dict(os.environ,env,clear=True))
        stack.enter_context(patch.object(c,'LOCKPATH',lock))
        stack.enter_context(patch.object(c,'work',return_value=p))
        stack.enter_context(patch.object(c,'reconstruct',return_value=p/'source'))
        stack.enter_context(patch.object(c.subprocess,'run',side_effect=run))
        stack.enter_context(patch.dict(sys.modules,{
            'coopanion_evidence':types.SimpleNamespace(validate=lambda *a:{}),
            'coopanion_failure':types.SimpleNamespace(safe_detail=lambda *a:{})}))
        return stack

    def clear_receipt(self, p):
        # Harness-only: avoid this iSH filesystem's repeated fd-rmtree inode check.
        a=p/'artifacts'
        if a.exists():
            for child in a.iterdir(): child.unlink()
            a.rmdir()

    def receipt(self, fx):
        p,d,*_=fx
        self.clear_receipt(p)
        self.assertEqual(c.failure('execute'),'boundary')
        r=json.loads((p/'artifacts/receipt.json').read_bytes())
        self.assertEqual(r['category'],'boundary'); self.assertEqual(r['detail'],{})
        self.assertNotIn(SENTINEL,c.encoded(r).decode())
        self.assertEqual(r['source_sha'],d['source_sha']); self.assertEqual(r['nonce'],d['nonce'])
        self.assertEqual(r['lock_sha256'],c.sha(c.LOCKPATH.read_bytes()))
        self.assertEqual(r['executionBoundary']['channel_sha256'],c.sha(pathlib.Path(c.__file__).read_bytes()))
        return r['executionBoundary']

    def test_01_sim_start_command_matrix(self):
        for stage in ('SIM_LIST','SIM_CREATE','SIM_BOOT','SIM_BOOTSTATUS'):
            for result in ('TIMEOUT','EXIT_NONZERO','SPAWN'):
                with self.subTest(stage=stage,result=result):
                    fx=self.fixture({stage:result})
                    with self.context(fx):
                        with self.assertRaises((subprocess.TimeoutExpired,OSError,c.Gate)): c.execute(fx[1])
                        s=self.receipt(fx); e=s['events'][-1]
                        self.assertEqual((e['stage'],e['command'],e['result']),(stage,stage,result))
                        self.assertTrue(s['before_private_invoke']); self.assertFalse(s['private_invoke_attempted'])
                        self.assertNotIn('PRIVATE_INVOKE',[x[0] for x in fx[4]])
                        if result=='EXIT_NONZERO': self.assertIs(type(e['exit']),int); self.assertEqual(e['exit'],23)
                        else: self.assertNotIn('exit',e)
                        self.assertTrue(all(t==180 for _,t in fx[4]))

    def test_02_bad_and_oversize_output_is_fixed_enum(self):
        for stage,mode in [('SIM_LIST','BAD'),('SIM_LIST','OVERSIZE'),('SIM_CREATE','BAD'),('SIM_CREATE','OVERSIZE'),('SIM_BOOT','OVERSIZE'),('SIM_BOOTSTATUS','OVERSIZE')]:
            with self.subTest(stage=stage,mode=mode):
                fx=self.fixture({stage:mode})
                with self.context(fx):
                    with self.assertRaises((ValueError,c.Gate)): c.execute(fx[1])
                    s=self.receipt(fx); self.assertEqual(s['events'][-1]['result'],'INVALID_OUTPUT')
                    self.assertEqual(s['events'][-1]['exit'],0); self.assertTrue(s['before_private_invoke'])

    def test_03_private_failure_keeps_finally(self):
        for mode in ('TIMEOUT','EXIT_NONZERO','SPAWN'):
            with self.subTest(mode=mode):
                fx=self.fixture({'PRIVATE_INVOKE':mode})
                with self.context(fx):
                    with self.assertRaises((subprocess.TimeoutExpired,OSError,c.Gate)): c.execute(fx[1])
                    s=self.receipt(fx)
                    self.assertFalse(s['before_private_invoke']); self.assertTrue(s['private_invoke_attempted'])
                    e=[e for e in s['events'] if e['stage']=='PRIVATE_INVOKE'][0]
                    self.assertEqual(e['result'],mode)
                    self.assertEqual(fx[4][-3:],[('PRIVATE_INVOKE',1800),('SIM_SHUTDOWN',60),('SIM_DELETE',60)])
                    self.assertNotIn('VALIDATE',[e['stage'] for e in s['events']])

    def test_04_cleanup_original_exception_and_nonzero_semantics(self):
        for stage in ('SIM_SHUTDOWN','SIM_DELETE'):
            for mode in ('TIMEOUT','SPAWN','EXIT_NONZERO'):
                with self.subTest(stage=stage,mode=mode):
                    fx=self.fixture({'PRIVATE_INVOKE':'TIMEOUT',stage:mode})
                    with self.context(fx):
                        expected=OSError if mode=='SPAWN' else subprocess.TimeoutExpired
                        with self.assertRaises(expected): c.execute(fx[1])
                        s=self.receipt(fx); e=[e for e in s['events'] if e['stage']==stage][0]
                        self.assertEqual(e['result'],mode)
                        if stage=='SIM_SHUTDOWN' and mode!='EXIT_NONZERO':
                            self.assertNotIn('SIM_DELETE',[x[0] for x in fx[4]])
        fx=self.fixture({'SIM_SHUTDOWN':'EXIT_NONZERO','SIM_DELETE':'EXIT_NONZERO'})
        with self.context(fx):
            c.execute(fx[1])  # Original cleanup nonzero return values are NOT newly gated.
            self.assertEqual([e['result'] for e in c.execution_summary(fx[1])['events'] if e['stage'] in ('SIM_SHUTDOWN','SIM_DELETE')],['EXIT_NONZERO','EXIT_NONZERO'])

    def test_05_absent_or_throwing_safe_detail_and_untrusted_gate(self):
        for absent in (True,False):
            fx=self.fixture({'SIM_LIST':'EXIT_NONZERO'} if absent else {'PRIVATE_INVOKE':'EXIT_NONZERO'})
            with self.context(fx):
                with patch.dict(sys.modules,{'coopanion_failure':types.SimpleNamespace(safe_detail=lambda *a:(_ for _ in ()).throw(RuntimeError(SENTINEL)))}):
                    with self.assertRaises(c.Gate): c.execute(fx[1])
                    self.assertEqual(self.receipt(fx)['before_private_invoke'],absent)
                with patch.dict(sys.modules,{'coopanion_failure':None}):
                    self.assertIn('events',self.receipt(fx))
                with patch.dict(sys.modules,{'coopanion_failure':types.SimpleNamespace(safe_detail=lambda *a:{})}):
                    self.assertIn('events',self.receipt(fx))
                self.clear_receipt(fx[0])
                c.failure('prefetch')
                self.assertNotIn('executionBoundary',json.loads((fx[0]/'artifacts/receipt.json').read_bytes()))

    def test_06_noncommand_stages_keep_original_exception(self):
        for stage,target in [('RECONSTRUCT','reconstruct'),('PRIVATE_ENV','private_env'),('VALIDATE','bounded_json'),('EXPORT','export')]:
            with self.subTest(stage=stage):
                fx=self.fixture(); error=RuntimeError(SENTINEL)
                with self.context(fx):
                    with patch.object(c,target,side_effect=error):
                        with self.assertRaises(RuntimeError) as caught: c.execute(fx[1])
                        self.assertIs(caught.exception,error)
                    s=self.receipt(fx); self.assertEqual(s['events'][-1]['stage'],stage)
                    self.assertEqual(s['events'][-1]['result'],'ERROR')
                    self.assertEqual(s['before_private_invoke'],stage in ('RECONSTRUCT','PRIVATE_ENV'))
        fx=self.fixture()
        fx[1]['support']=[{'path':'bad','sha256':'0'*64,'oid':'0'*40,'size':1}]
        fx[2].write_bytes(c.encoded(fx[1])); (fx[0]/'roothide').mkdir(); (fx[0]/'roothide/bad').write_bytes(b'x')
        with self.context(fx):
            with self.assertRaises(c.Gate): c.execute(fx[1])
            s=self.receipt(fx); self.assertEqual(s['events'][-1],{'stage':'SUPPORT','command':'NONE','result':'ERROR'})
            self.assertTrue(s['before_private_invoke'])

    def test_07_identity_staleness_and_exact_type_filter(self):
        fx=self.fixture({'SIM_LIST':'EXIT_NONZERO'})
        with self.context(fx):
            with self.assertRaises(c.Gate): c.execute(fx[1])
            original=copy.deepcopy(c._EXECUTION); self.assertIsNotNone(c.execution_summary(fx[1]))
            for key in ('GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','SOURCE_SHA','GITHUB_REF','SOURCE_REPO','GITHUB_REPOSITORY'):
                with patch.dict(os.environ,{key:'drift'}): self.assertIsNone(c.execution_summary(fx[1]))
            for key in ('source_sha','nonce'):
                bad=dict(fx[1]); bad[key]='f'*len(bad[key]); self.assertIsNone(c.execution_summary(bad))
            old=fx[2].read_bytes(); fx[2].write_bytes(old+b' ')
            self.assertIsNone(c.execution_summary(fx[1])); fx[2].write_bytes(old)
            builder=fx[0]/'builder.py'; builder.write_bytes(pathlib.Path(c.__file__).read_bytes())
            with patch.object(c,'__file__',str(builder)):
                self.assertIsNotNone(c.execution_summary(fx[1])); builder.write_bytes(b'changed')
                self.assertIsNone(c.execution_summary(fx[1]))
            for key,value in [('exit',True),('result',SENTINEL),('raw',SENTINEL),('command',SENTINEL)]:
                c._EXECUTION=copy.deepcopy(original); c._EXECUTION['events'][-1][key]=value
                self.assertIsNone(c.execution_summary(fx[1]))
            c._EXECUTION=copy.deepcopy(original)
            c.execution_begin(dict(fx[1],nonce='f'*64))
            self.assertIsNone(c._EXECUTION); self.assertIsNone(c.execution_summary(fx[1]))
        fx=self.fixture({'SIM_LIST':'BOOL'})
        with self.context(fx):
            c.execute(fx[1])
            e=[e for e in c.execution_summary(fx[1])['events'] if e['stage']=='SIM_LIST'][0]
            self.assertEqual(e['result'],'ERROR'); self.assertNotIn('exit',e)

    def test_08_success_receipt_enum_bounds_and_original_require(self):
        fx=self.fixture()
        with self.context(fx):
            c.execute(fx[1]); s=c.execution_summary(fx[1])
            self.assertEqual([e['stage'] for e in s['events']],['RECONSTRUCT','PRIVATE_ENV','SUPPORT','SIM_LIST','SIM_CREATE','SIM_BOOT','SIM_BOOTSTATUS','PRIVATE_INVOKE','SIM_SHUTDOWN','SIM_DELETE','VALIDATE','EXPORT'])
            self.assertTrue(all(e['result']=='OK' for e in s['events']))
            r=json.loads((fx[0]/'artifacts/receipt.json').read_bytes()); self.assertEqual(r['status'],'PASS')
            self.assertEqual(r['executionBoundary']['events'][-1]['result'],'STARTED')
            self.assertEqual(r['executionBoundary']['events'][-1]['stage'],'EXPORT')
            self.assertNotIn(SENTINEL,c.encoded(r).decode()); self.assertLess(len(c.encoded(s)),4096)
            self.assertTrue(all(type(e['exit']) is int for e in s['events'] if 'exit' in e))
            for e in s['events']:
                self.assertIn(e['stage'],c.EXEC_STAGES); self.assertIn(e['result'],c.EXEC_RESULTS)
                self.assertTrue(set(e)<={'stage','command','result','exit'})
            with patch.dict(os.environ,{'GH_TOKEN':SENTINEL}):
                with self.assertRaises(c.Gate): c.execute(fx[1])
            self.assertEqual(c.execution_summary(fx[1])['events'],[])
            with patch.dict(os.environ,{'SOURCE_REPO_TOKEN':SENTINEL}):
                with self.assertRaises(c.Gate): c.execute(fx[1])

if __name__=='__main__': unittest.main(verbosity=2)
