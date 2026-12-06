"""Fixed diagnostic vocabulary only; never return arbitrary private strings."""
PHASES=set('INPUT FREEZE RESOURCES PREREQUISITE NATIVE_ARM64 NATIVE_ARM64E SIMULATOR_BUILD SIMULATOR_PREREQUISITE SIMULATOR_RUN RUNTIME_VALIDATE POST_RESOURCE_VERIFY SIMULATOR_CLEANUP'.split())
CATEGORIES=set('OUTPUT_NOT_FRESH OUTPUT_SCOPE NONCE RUN_BINDING SOURCE_HASH APPLE_OR_ROOTHIDE_MISSING ROOTHIDE_HASH NOT_APPLE_CLANG MACHO SIGNATURE CONSTRUCTOR ROOTHIDE_LINK ENTRY_SYMBOL SUBPROCESS SUBPROCESS_TIMEOUT SUBPROCESS_SPAWN IOS_RUNTIME_OR_TYPE_MISSING SIM_UDID REQUIRE_ONE_BOOTED_IOS_SIM RUNTIME_NO_RECEIPT RUNTIME_BINDING WK_GATE_FAILED SIX_REQUIRED WORDS ACK TERMINAL WEBGL SCREENSHOT_PATH SCREENSHOT SCREENSHOT_BUDGET NEGATIVES POST_MUTATION POST_INDEX VALIDATION INTERRUPTED'.split())
RUNTIME=set('global-timeout stage-timeout resource-init bridge-class fixture-concurrent-tick sample-word-absent command-ack-mismatch opaque-or-subframe-negative webgl-empty snapshot snapshot-empty-or-budget dispose-frame-remains production-bridge-rejected wk-provisional wk-navigation webcontent-terminated negative-post bridge-negative resource-budget negative-resource-init scheme-negative-not-rejected'.split())
COMMANDS=set('clang-path clang-version device-sdk sim-sdk fixture-build fixture-sign fixture-verify sim-inventory sim-create sim-boot sim-bootstatus sim-devices sim-install sim-launch sim-container sim-app-container sim-shutdown sim-delete'.split())
for a in ('arm64','arm64e'):
    COMMANDS.update(a+'-'+s for s in ('link','sign','verify','deps','symbols','sections'))
    COMMANDS.update(a+'-'+a+'-'+s for s in ('PetDFYCoopanionMain','PetDFYCoopanionBridge','PetDFYCoopanionResources'))
FIGURES={'coo','whale','claude-chan','gpt-chan','gemini-chan','grok-chan'}
COMPILER_SOURCES={'FIXTURE':'fixture/Fixture.m','MAIN':'project/Hooks/PetDFYCoopanionMain.m','BRIDGE':'project/Sources/PetDFYCoopanionBridge.m','RESOURCES':'project/Sources/PetDFYCoopanionResources.m'}
COMPILER_CATEGORIES=set('MISSING_HEADER UNDECLARED_SYMBOL MISSING_MEMBER BAD_RECEIVER DEPRECATED AVAILABILITY ARC OBJC_METHOD UNUSED LINK_UNDEFINED LINK_PLATFORM OTHER'.split())
def compiler_detail(gate,d):
    """No private strings; accept only exact source hash from the sealed manifest."""
    f=gate.get('failure',{});s=gate.get('subprocessFailure',{})
    if f.get('phase')!='SIMULATOR_BUILD' or f.get('category')!='SUBPROCESS' or s.get('commandID')!='fixture-build' or s.get('category')!='EXIT_NONZERO':return []
    rows=gate.get('compilerDiagnostics',[])
    if not isinstance(rows,list) or len(rows)>4:return []
    manifest={r['path']:r['sha256'] for r in d.get('files',[]) if isinstance(r,dict) and isinstance(r.get('path'),str) and isinstance(r.get('sha256'),str)}
    out=[]
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'sourceID','line','severity','category','sourceSHA256'}:return []
        source=r['sourceID'];line=r['line']
        if not isinstance(source,str) or source not in COMPILER_SOURCES or type(line) is not int or not 1<=line<=10000:return []
        if not isinstance(r['severity'],str) or r['severity'] not in {'error','fatal','warning'} or not isinstance(r['category'],str) or r['category'] not in COMPILER_CATEGORIES:return []
        digest=manifest.get(COMPILER_SOURCES[source])
        if not isinstance(digest,str) or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest) or r['sourceSHA256']!=digest:return []
        out.append(dict(r))
    return out
FIXTURE_SIGN_SOURCES={'GATE':'build-tools/apple_gate.py','DIAGNOSTICS':'build-tools/fixture_sign_diagnostics.py','FIXTURE':'fixture/Fixture.m','PATHS':'fixture/PetDFYCoopanionPaths.h','PROBE':'fixture/probe.js','FIXTURE_SUMS':'fixture/SHA256SUMS.json','SOURCE_LOCK':'SOURCE-LOCK.json'}
FIXTURE_SIGN_CHECKS=set('bundleDirectory executableRegular infoDictionary infoExecutableMatches infoIdentifierMatches infoPackageAPPL resourcesDirectory resourceIndexMatches catalogMatches probeMatches bindingMatches topLevelExpected'.split())
FIXTURE_SIGN_CATEGORIES=set('UNKNOWN BUNDLE_FORMAT RESOURCE_DETRITUS UNSIGNED_OBJECT SEALED_RESOURCE MODIFIED_SIGNATURE SIGNING_INTERNAL'.split())
def fixture_sign_detail(gate,d):
    """Optional diagnostics only; fixed keys, strict types, sealed source hashes."""
    f=gate.get('failure',{});s=gate.get('subprocessFailure',{})
    if type(f) is not dict or type(s) is not dict:return None
    if f.get('phase')!='SIMULATOR_BUILD' or f.get('category')!='SUBPROCESS' or s.get('commandID')!='fixture-sign' or s.get('category')!='EXIT_NONZERO':return None
    if type(s.get('exitCode')) is not int or not -255<=s['exitCode']<=255 or s['exitCode']==0:return None
    e=gate.get('fixtureSignEvidence')
    if type(e) is not dict or set(e)!={'schema','observation','category','sourceSHA256','executableSHA256','checks'}:return None
    if type(e['schema']) is not int or e['schema']!=1 or e['observation']!='AFTER_FAILED_SIGN':return None
    if type(e['category']) is not str or e['category'] not in FIXTURE_SIGN_CATEGORIES:return None
    def digest(x):return type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)
    if not digest(e['executableSHA256']):return None
    checks=e['checks'];sources=e['sourceSHA256']
    if type(checks) is not dict or set(checks)!=FIXTURE_SIGN_CHECKS or not all(type(v) is bool for v in checks.values()):return None
    if type(sources) is not dict or set(sources)!=set(FIXTURE_SIGN_SOURCES):return None
    files=d.get('files')
    if type(files) is not list or not 0<len(files)<100:return None
    manifest={}
    for record in files:
        if type(record) is not dict or type(record.get('path')) is not str or record['path'] in manifest:return None
        manifest[record['path']]=record.get('sha256')
    for source,path in FIXTURE_SIGN_SOURCES.items():
        if not digest(sources[source]) or not digest(manifest.get(path)) or sources[source]!=manifest[path]:return None
    b=gate.get('binding',{})
    if b.get('sourceLockSHA256')!=sources['SOURCE_LOCK']:return None
    fixture=b.get('fixtureSHA256')
    if type(fixture) is not dict:return None
    for key in ('FIXTURE','PATHS','PROBE'):
        if fixture.get(FIXTURE_SIGN_SOURCES[key])!=sources[key]:return None
    return {'schema':1,'observation':'AFTER_FAILED_SIGN','category':e['category'],
            'executableSHA256':e['executableSHA256'],'sourceSHA256':dict(sources),'checks':dict(checks)}

def safe_detail(gate,runtime,d,env):
    b=gate.get('binding',{})
    expected={'sourceCommit':d.get('source_sha'),'builderCommit':env.get('GITHUB_SHA'),'runId':env.get('GITHUB_RUN_ID'),'nonce':d.get('nonce'),'filesSHA256':d.get('files_sha256'),'catalogSHA256':d.get('catalog_sha256')}
    if not all(isinstance(v,str) and b.get(k)==v for k,v in expected.items()):return {}
    out={};f=gate.get('failure',{})
    for k,allowed in (('phase',PHASES),('category',CATEGORIES)):
        if f.get(k) in allowed:out['apple_'+k]=f[k]
    s=gate.get('subprocessFailure',{})
    if s.get('commandID') in COMMANDS and s.get('category') in {'TIMEOUT','SPAWN','EXIT_NONZERO'} and type(s.get('exitCode')) is int and -255<=s['exitCode']<=255:
        out['commandID']=s['commandID'];out['exitCode']=s['exitCode'];out['subprocessCategory']=s['category']
    # Optional diagnostic parsing must never mask the original bounded failure.
    try:
        compiler=compiler_detail(gate,d)
        if compiler:out['compilerDiagnostics']=compiler
    except Exception:pass
    try:
        sign=fixture_sign_detail(gate,d)
        if sign is not None:out['fixtureSignEvidence']=sign
    except Exception:pass
    link=gate.get('compilerLinkCategory')
    if f.get('phase')=='SIMULATOR_BUILD' and f.get('category')=='SUBPROCESS' and s.get('commandID')=='fixture-build' and s.get('category')=='EXIT_NONZERO' and isinstance(link,str) and link in {'LINK_UNDEFINED','LINK_PLATFORM','LINK_OTHER'}:
        out['compilerLinkCategory']=link
    if runtime.get('binding')==b and runtime.get('status')=='FAIL':
        if runtime.get('category') in RUNTIME:out['runtimeCategory']=runtime['category']
        fs=runtime.get('figures',[])
        if isinstance(fs,list) and 0<len(fs)<=6 and fs[-1].get('figureId') in FIGURES:
            out['figureId']=fs[-1]['figureId']
            seq=fs[-1].get('frameSequences',[])
            if isinstance(seq,list) and len(seq)<=12:out['framesObserved']=len(seq)
    return out
