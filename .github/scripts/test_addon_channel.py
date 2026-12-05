#!/usr/bin/env python3
"""Offline adversarial tests; all source/log/binary fixtures are synthetic."""
import contextlib, hashlib, io, json, os, pathlib, stat, subprocess, sys, tempfile, unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import addon_channel as c
S='a'*40
SECRET='SYNTHETIC_PRIVATE_LOG_SECRET_NEVER_PUBLIC'
TC={'clang_version':'Apple clang version 17.0.0 (clang-1700.0.13.5)','iphoneos_sdk':'17.5'}

def fake_inspect(path,name):
    b=pathlib.Path(path).read_bytes()
    deps=['CoreFoundation','Foundation','Preferences','UIKit']+(['Substrate'] if name==c.BRIDGE else [])
    return {'file':name,'sha256':hashlib.sha256(b).hexdigest(),'size':len(b),
        'architectures':['arm64','arm64e'],'signature_identifier':c.SIGN_IDS[name],
        'install_name_status':'PASS','signature_status':'PASS',
        'dependency_families':deps,'objc_class_count':1,'objc_auth_field_audit':'PASS'}

def synthetic_evidence(rows):
    import addon_evidence as e
    m={'scripts/'+n:'b'*64 for n in e.SCRIPTS};m['preferences/tests/native_gui/main.m']='c'*64;m['preferences/tests/native_lifecycle/main.m']='e'*64
    f={'schema_version':1,'platform':'iOS Simulator','framework':'UIKit','status':'PASS','source_manifest_sha256':e.digest(m),'harness_sha256':'c'*64,'cases':10,'simulator_runtime':'26.0','simulator_arch':'arm64'}
    nonce='f'*48
    def arm(name,event):return {'schema_version':1,'nonce':nonce,'source_manifest_sha256':e.digest(m),'arm':name,'status':'PASS','terminal':2,'route_returned':True,'overflow':False,'events':[{'seq':1,'event':event,'flags':31,'appearances':1}]}
    life={'schema_version':1,'platform':'iOS Simulator','framework':'UIKit','status':'PASS','scope':'diagnostic-only','source_manifest_sha256':e.digest(m),'runner_sha256':'b'*64,'harness_sha256':'e'*64,'arms':[arm('baseline',6),arm('layout',6)],'interpretation':'window-present-both'}
    return {'source_manifest':m,'apple_build':{'platform':'Darwin','architectures':['arm64','arm64e']},'audits':{n:{'sha256':r['sha256'],'normalized_receipt_sha256':'d'*64} for n,r in zip(('prefs','bridge'),rows)},'uikit_fixture':f,'uikit_lifecycle':life}

class BoundaryTests(unittest.TestCase):
    def test_inputs_are_exact(self):
        self.assertEqual(c.validate_inputs(c.REPO,S,c.SOURCE_DIR),(c.REPO,S,c.SOURCE_DIR))
        for args in [('evil/repo',S,c.SOURCE_DIR),(c.REPO,'main',c.SOURCE_DIR),(c.REPO,S,'../petdfy-addon'),(c.REPO,S,'/petdfy-addon'),(c.REPO,S,'petdfy-addon/*')]:
            with self.assertRaises(c.GateError): c.validate_inputs(*args)

    def test_api_paths_are_restricted_to_exact_private_repo(self):
        root='/repos/'+c.REPO
        self.assertEqual(c.validate_api_path(root),root)
        query=root+'/git/trees/'+'a'*40+'?recursive=1'
        self.assertEqual(c.validate_api_path(query),query)
        for path in ('/repos/attacker/repo',root+'-evil',root+'/../other',root+'\nX: y',None):
            with self.subTest(path=path),self.assertRaises(c.GateError): c.validate_api_path(path)

    def test_private_failure_classifier_returns_only_fixed_categories(self):
        with tempfile.TemporaryDirectory() as d:
            project=pathlib.Path(d); out=project/'artifacts'; out.mkdir()
            self.assertEqual(c.classify_private_build_failure(project),'native-fixture')
            (out/'uikit-fixture.json').write_text(json.dumps({'platform':'iOS Simulator','framework':'UIKit','status':'PASS','cases':10}))
            self.assertEqual(c.classify_private_build_failure(project),'build-setup')
            trace=out/'build-commands.json'
            trace.write_text(json.dumps([{'label':'prefs-arm64-Unit','argv':['clang','private/path'], 'exit':1}]))
            self.assertEqual(c.classify_private_build_failure(project),'device-compile')
            trace.write_text(json.dumps([{'label':'bridge-arm64-link','argv':['clang','private/path'], 'exit':1}]))
            self.assertEqual(c.classify_private_build_failure(project),'device-link')
            trace.write_text(SECRET)
            self.assertEqual(c.classify_private_build_failure(project),'build-unknown')

    def test_native_trace_maps_only_reviewed_lines_to_enums(self):
        with tempfile.TemporaryDirectory() as d:
            project=pathlib.Path(d); script=project/'scripts'/'run_native_gui.py'; script.parent.mkdir()
            script.write_text('synthetic fixed runner')
            harness=project/'preferences/tests/native_gui/main.m';harness.parent.mkdir(parents=True);harness.write_text('synthetic fixed harness')
            log=project/'private.log'; log.write_text('Traceback private detail\n  File "/runner/run_native_gui.py", line 91, in main\n'+SECRET)
            with patch.object(c.hashlib,'sha256') as digest:
                digest.return_value.hexdigest.side_effect=['387e9687b161eda1544e24bf659214b1c8b557b018d3d53f2b33f6ee78393643', '2fd49a3509c3eea21fa0790f4678a653f66ffb4cfb38850789868b10577ee8bc']
                self.assertEqual(c.classify_native_failure(project,log),'native-runtime-unavailable')
            log.write_text('Traceback private detail\n'+SECRET)
            self.assertEqual(c.classify_native_failure(project,log),'native-fixture')
            out=project/'artifacts';out.mkdir();ev=out/'native-progress-diagnostic.json'
            base={'schema_version':1,'code':'timeout','nonce':'a'*48,'source_manifest_sha256':'d'*64,'detail':{'case_index':2,'phase':9,'sequence':34,'site':10,'mask':511,'appearances':1,'calls':0,'rejects':0}}
            def classify_progress(obj,harness_hash='2fd49a3509c3eea21fa0790f4678a653f66ffb4cfb38850789868b10577ee8bc',manifest='d'*64):
                ev.write_text(json.dumps(obj))
                with patch.object(c.hashlib,'sha256') as digest, patch.object(c,'_native_manifest_digest',return_value=manifest):
                    digest.return_value.hexdigest.side_effect=['387e9687b161eda1544e24bf659214b1c8b557b018d3d53f2b33f6ee78393643',harness_hash]
                    return c.classify_native_failure(project,log)
            got=classify_progress(base)
            self.assertEqual(got,'native-timeout-case-2-phase-9-site-10-mask-511-appearances-1-calls-0-rejects-0');self.assertNotIn(SECRET,got)
            for mutate in (
                lambda x:x.update(extra=SECRET),
                lambda x:x.update(nonce='bad'),
                lambda x:x.update(source_manifest_sha256='e'*64),
                lambda x:x['detail'].update(case_index=True),
                lambda x:x['detail'].update(phase=99),
                lambda x:x['detail'].update(sequence=1025),
                lambda x:x['detail'].update(mask=1024),
                lambda x:x['detail'].update(site=19),
                lambda x:x['detail'].update(case_index=10),
            ):
                bad=json.loads(json.dumps(base));mutate(bad);self.assertEqual(classify_progress(bad),'native-progress-invalid')
            missing={'schema_version':1,'code':'progress-missing','nonce':'a'*48,'source_manifest_sha256':'d'*64,'detail':None}
            self.assertEqual(classify_progress(missing),'native-timeout-progress-missing')
            self.assertEqual(classify_progress(base,harness_hash='0'*64),'native-fixture')
            self.assertEqual(classify_progress(base,manifest='e'*64),'native-progress-invalid')

    def test_path_traversal_and_symlinks_rejected_pre_download(self):
        for name in ('../escape','petdfy-addon/../../escape','/absolute','a\\b','a//b'):
            with self.assertRaises(c.GateError): c.safe_rel(name)
        entries=[{'path':'petdfy-addon/source.m','type':'blob','mode':'120000','size':1,'sha':'0'*40}]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(c.GateError): c.materialize_tree(pathlib.Path(d),entries,lambda _:self.fail('must not fetch'))
        entries=[{'path':'petdfy-addon/../escape','type':'blob','mode':'100644','size':0,'sha':'0'*40}]
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(c.GateError): c.materialize_tree(pathlib.Path(d),entries,lambda _:b'')

    def test_exact_git_blob_materialization(self):
        data=b'synthetic private source fixture\n'; oid=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        entries=[{'path':'other/ignored','type':'blob','mode':'100644','size':1,'sha':'0'*40},
                 {'path':'petdfy-addon/scripts/check.py','type':'blob','mode':'100644','size':len(data),'sha':oid}]
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d); self.assertEqual(c.materialize_tree(root,entries,lambda got:data),1)
            p=root/'scripts/check.py'; self.assertEqual(p.read_bytes(),data); self.assertEqual(p.stat().st_mode&0o777,0o600)

    def test_builder_environment_is_allowlisted(self):
        with tempfile.TemporaryDirectory() as d:
            env=c.build_environment(d)
            self.assertEqual(set(env),{'PATH','HOME','TMPDIR','LANG','LC_ALL'})
            self.assertFalse(any(x in ' '.join(env.values()).upper() for x in ('TOKEN','SECRET','PASSWORD','API_KEY')))
        with patch.dict(os.environ,{'GH_TOKEN':SECRET,'ACTIONS_RUNTIME_TOKEN':SECRET},clear=False):
            c.scrub_parent_env(); self.assertNotIn('GH_TOKEN',os.environ); self.assertNotIn('ACTIONS_RUNTIME_TOKEN',os.environ)

    def test_wrapper_cli_rejects_hostile_inputs_without_echo(self):
        with tempfile.TemporaryDirectory() as d:
            env={'PATH':os.environ.get('PATH',''),'RUNNER_TEMP':d,'SOURCE_REPO':'attacker/repo','SOURCE_SHA':SECRET,'SOURCE_PATH':'../x','GH_TOKEN':SECRET}
            p=subprocess.run([sys.executable,str(pathlib.Path(c.__file__)),'run'],env=env,capture_output=True,text=True)
            self.assertNotEqual(p.returncode,0)
            self.assertNotIn(SECRET,p.stdout+p.stderr)
            self.assertEqual(p.stdout,'')
            self.assertIn('stage=input category=repo line=0',p.stderr)

    def test_raw_builder_log_stays_private_and_is_not_echoed(self):
        with tempfile.TemporaryDirectory() as d:
            log=pathlib.Path(d)/'private.log'; stdout=io.StringIO(); stderr=io.StringIO()
            cmd=[sys.executable,'-c',f'import sys; print({SECRET!r}); sys.exit(9)']
            with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                with self.assertRaises(c.GateError) as e: c.execute_private(cmd,d,{'PATH':os.environ.get('PATH','')},log,sandbox=False)
            self.assertEqual((e.exception.stage,e.exception.category),('compile','native-fixture'))
            self.assertIn(SECRET,log.read_text()); self.assertEqual(log.stat().st_mode&0o777,0o600)
            self.assertNotIn(SECRET,stdout.getvalue()+stderr.getvalue())

    def make_bundle(self, tmp):
        project=pathlib.Path(tmp)/'project'; out=project/'artifacts'; out.mkdir(parents=True)
        for n in c.FILES: (out/n).write_bytes((b'SYNTHETIC_MACHO_FIXTURE_'+n.encode())*16)
        (out/'unpublished-private-build.log').write_text(SECRET)
        with patch.object(c,'inspect_binary',side_effect=fake_inspect), patch.object(c,'build_evidence',side_effect=lambda project,rows:synthetic_evidence(rows)):
            root,digest=c.create_artifacts(project,tmp,S,TC)
        return project,root,digest

    def test_only_two_components_and_bounded_receipt_are_staged(self):
        with tempfile.TemporaryDirectory() as d:
            project,root,digest=self.make_bundle(d)
            self.assertEqual({p.name for p in root.iterdir()},set(c.FILES)|{'receipt.json'})
            self.assertEqual(hashlib.sha256((root/'receipt.json').read_bytes()).hexdigest(),digest)
            rec=json.loads((root/'receipt.json').read_bytes())
            self.assertEqual(set(rec),c.RECEIPT_KEYS); self.assertEqual(rec['fixtures'],[])
            self.assertNotIn(SECRET,(root/'receipt.json').read_text())
            self.assertNotIn(SECRET,''.join(p.name for p in root.iterdir()))
            self.assertEqual((project/'artifacts/unpublished-private-build.log').read_text(),SECRET)

    def test_extra_file_and_symlink_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            _,root,_=self.make_bundle(d); (root/'extra.log').write_text(SECRET)
            with patch.object(c,'inspect_binary',side_effect=fake_inspect):
                with self.assertRaises(c.GateError): c.validate_artifact_dir(root,S)
        with tempfile.TemporaryDirectory() as d:
            _,root,_=self.make_bundle(d); p=root/c.PREFS; p.unlink(); p.symlink_to(root/c.BRIDGE)
            with patch.object(c,'inspect_binary',side_effect=fake_inspect):
                with self.assertRaises(c.GateError): c.validate_artifact_dir(root,S)

    def test_hash_source_and_schema_injection_fail_closed(self):
        for mutate in ('hash','source','extra','fixture','status','absolute'):
            with self.subTest(mutate=mutate),tempfile.TemporaryDirectory() as d:
                _,root,_=self.make_bundle(d); rp=root/'receipt.json'; obj=json.loads(rp.read_text())
                if mutate=='hash': obj['components'][0]['sha256']='0'*64
                elif mutate=='source': obj['source_sha']='b'*40
                elif mutate=='extra': obj['private_path']=SECRET
                elif mutate=='fixture': obj['fixtures']=[SECRET]
                elif mutate=='status': obj['components'][0]['objc_auth_field_audit']='NOT_AUDITED'
                elif mutate=='absolute': obj['toolchain']['clang_version']='/private/'+SECRET
                rp.write_bytes(c.canonical(obj))
                with patch.object(c,'inspect_binary',side_effect=fake_inspect):
                    with self.assertRaises(c.GateError): c.validate_artifact_dir(root,S)

    def test_receipt_limits_and_unverified_binary_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            _,root,_=self.make_bundle(d); rp=root/'receipt.json'; rp.write_bytes(b'x'*(c.MAX_RECEIPT+1))
            with self.assertRaises(c.GateError): c.validate_artifact_dir(root,S)
        with tempfile.TemporaryDirectory() as d:
            _,root,_=self.make_bundle(d); p=root/c.BRIDGE; p.write_bytes(b'not a Mach-O')
            with patch.object(c,'inspect_binary',side_effect=c.GateError('validate','macho')):
                with self.assertRaises(c.GateError): c.validate_artifact_dir(root,S)
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'fake'; p.write_bytes(b'not a fat Mach-O')
            with self.assertRaises(c.GateError): c.inspect_binary(p,c.PREFS)

    def signature_fixture(self, special=True, alternate=False):
        import struct
        ident='com.petdfy.addon.preferences'; code=b'A'*128; off=len(code); hs=32
        req=struct.pack('>II',0xfade0c01,8) if special else None
        special_map={2:req} if special else {}
        def cd_for():
            ns=max(special_map,default=0); ioff=44
            hoff=44+len(ident)+1+ns*hs; nc=1; cl=hoff+nc*hs
            b=bytearray(cl)
            struct.pack_into('>9I',b,0,0xfade0c02,cl,0x20001,2,hoff,ioff,ns,nc,off)
            struct.pack_into('>4B',b,36,hs,2,0,7)
            b[ioff:ioff+len(ident)]=ident.encode()
            for i in range(1,ns+1):
                if i in special_map: b[hoff-i*hs:hoff-(i-1)*hs]=hashlib.sha256(special_map[i]).digest()
            b[hoff:hoff+hs]=hashlib.sha256(code).digest()
            return bytes(b)
        cd=cd_for(); items=[(0,cd)]
        if special: items.append((2,req))
        if alternate: items.append((0x1000,cd_for()))
        total=12+8*len(items)+sum(len(x) for _,x in items); sig=bytearray(total)
        struct.pack_into('>III',sig,0,0xfade0cc0,total,len(items)); cursor=12+8*len(items)
        for i,(slot,b) in enumerate(items):
            struct.pack_into('>II',sig,12+8*i,slot,cursor); sig[cursor:cursor+len(b)]=b; cursor+=len(b)
        return code+sig,off,len(sig),ident

    def test_fat_arm64e_subtype_requires_versioned_user_abi(self):
        import struct
        def fat(sub):
            hdr=struct.pack('>II',c.FAT_MAGIC,2); end=48
            entries=struct.pack('>IIIII',c.CPU_ARM64,0,end,32,0)+struct.pack('>IIIII',c.CPU_ARM64,sub,end+32,32,0)
            return hdr+entries+b'X'*64
        self.assertEqual(set(c.parse_fat(fat(0x80000002))),{'arm64','arm64e'})
        with self.assertRaises(c.GateError): c.parse_fat(fat(2))
        with self.assertRaises(c.GateError): c.parse_fat(fat(0x81000002))

    def test_signature_verifies_code_and_special_hashes_and_alternates(self):
        data,off,size,ident=self.signature_fixture(special=True,alternate=True)
        self.assertTrue(c.check_code_signature(data,off,size,ident,(off,size)))
        corrupted=bytearray(data); corrupted[0]^=1
        with self.assertRaises(c.GateError): c.check_code_signature(bytes(corrupted),off,size,ident,(off,size))
        badlink=(0,size)
        with self.assertRaises(c.GateError): c.check_code_signature(data,off,size,ident,badlink)
        bad=bytearray(data); bad[off+40]^=1
        with self.assertRaises(c.GateError): c.check_code_signature(bytes(bad),off,size,ident,(off,size))

    def test_signature_rejects_missing_special_slot_and_unknown_superblob_slot(self):
        data,off,size,ident=self.signature_fixture(special=True,alternate=True)
        # Remove the special slot hash from the alternate CodeDirectory.
        bad=bytearray(data); superblob=bad[off:off+size]
        _,_,count=__import__('struct').unpack_from('>III',superblob,0)
        alt_off=None
        for i in range(count):
            slot,rel=__import__('struct').unpack_from('>II',superblob,12+8*i)
            if slot==0x1000: alt_off=off+rel
        self.assertIsNotNone(alt_off)
        # The alternate has nspecial=2; zero its slot-2 hash.
        import struct
        hoff=struct.unpack_from('>I',bad,alt_off+16)[0]
        bad[alt_off+hoff-2*32:alt_off+hoff-32]=bytes(32)
        with self.assertRaises(c.GateError): c.check_code_signature(bytes(bad),off,size,ident,(off,size))
        unknown=bytearray(data); struct.pack_into('>II',unknown,off+12,0x10000,struct.unpack_from('>I',unknown,off+16)[0])
        with self.assertRaises(c.GateError): c.check_code_signature(bytes(unknown),off,size,ident,(off,size))

    def test_receipt_schema_rejects_unbounded_values(self):
        with tempfile.TemporaryDirectory() as d:
            _,root,_=self.make_bundle(d); obj=json.loads((root/'receipt.json').read_text())
            obj['toolchain']['clang_version']='x'*1000
            with self.assertRaises(c.GateError): c.validate_receipt(obj,S)
            obj=json.loads((root/'receipt.json').read_text()); obj['components'][0]['size']=c.MAX_BINARY+1
            with self.assertRaises(c.GateError): c.validate_receipt(obj,S)

if __name__=='__main__': unittest.main(verbosity=2)
