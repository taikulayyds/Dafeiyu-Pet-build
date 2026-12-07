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

# Fixed optional runtime projection. The enclosing failure and all old detail survive rejection.
FIRST_FRAME_PHASES=set('SETUP WAIT_READY FIRST_TICK TICK COMMAND SNAPSHOT WAIT_DISPOSE VERIFY_DISPOSE WAIT_RELEASE BRIDGE_NEGATIVE SCHEME_NEGATIVE RESOURCE_NEGATIVE'.split())
FIRST_FRAME_NATIVE_BOOLS=set('contextPresent kvcAvailable didFinishForwarded initialized ready closed inflight'.split())
FIRST_FRAME_PAGE_BOOLS=set('dom loaded moduleEntry stage iframe moduleScript'.split())
def first_frame_detail(gate,runtime,d):
    if type(runtime) is dict and type(runtime.get('firstFrameDiagnostic')) is dict and type(runtime['firstFrameDiagnostic'].get('schema')) is int and runtime['firstFrameDiagnostic']['schema']==2:return first_frame_detail_v2(gate,runtime,d)
    f=gate.get('failure',{});b=gate.get('binding',{})
    if type(f) is not dict or f.get('phase')!='RUNTIME_VALIDATE' or f.get('category')!='WK_GATE_FAILED':return None
    if runtime.get('binding')!=b or runtime.get('status')!='FAIL' or runtime.get('category') not in RUNTIME:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or set(e) not in ({'schema','phase','sourceSHA256','fixtureSHA256','native','pageQuery'},{'schema','phase','sourceSHA256','fixtureSHA256','native','pageQuery','page'}):return None
    if type(e['schema']) is not int or e['schema']!=1 or type(e['phase']) is not str or e['phase'] not in FIRST_FRAME_PHASES:return None
    def digest(x):return type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x)
    files=d.get('files')
    if type(files) is not list or not 0<len(files)<100:return None
    manifest={}
    for r in files:
        if type(r) is not dict or type(r.get('path')) is not str or r['path'] in manifest:return None
        manifest[r['path']]=r.get('sha256')
    source=e['sourceSHA256']
    if not digest(source) or source!=manifest.get('SOURCE-LOCK.json') or source!=b.get('sourceLockSHA256'):return None
    fixture=e['fixtureSHA256'];expected={'fixture/Fixture.m','fixture/PetDFYCoopanionPaths.h','fixture/probe.js'}
    if type(fixture) is not dict or set(fixture)!=expected or fixture!=b.get('fixtureSHA256'):return None
    for k,v in fixture.items():
        if not digest(v) or v!=manifest.get(k):return None
    native=e['native']
    if type(native) is not dict or set(native)!=FIRST_FRAME_NATIVE_BOOLS|{'sent','received','frames'}:return None
    if not all(type(native[k]) is bool for k in FIRST_FRAME_NATIVE_BOOLS):return None
    if not all(type(native[k]) is int and 0<=native[k]<=65535 for k in ('sent','received','frames')):return None
    query=e['pageQuery']
    if type(query) is not str or query not in {'NOT_ATTEMPTED','DEADLINE','ERROR','INVALID','OK'}:return None
    out={'schema':1,'phase':e['phase'],'sourceSHA256':source,'fixtureSHA256':dict(fixture),'native':dict(native),'pageQuery':query}
    if query=='OK':
        page=e.get('page')
        if type(page) is not dict or set(page)!=FIRST_FRAME_PAGE_BOOLS|{'error','csp'}:return None
        if not all(type(page[k]) is bool for k in FIRST_FRAME_PAGE_BOOLS):return None
        if type(page['error']) is not str or page['error'] not in {'NONE','SCRIPT','RESOURCE','REJECTION'}:return None
        if type(page['csp']) is not str or page['csp'] not in {'NONE','SCRIPT','FRAME','CONNECT','OTHER'}:return None
        out['page']=dict(page)
    elif 'page' in e:return None
    return out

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
    try:
        first=first_frame_detail(gate,runtime,d)
        if first is not None:
            out['firstFrameDiagnostic']=first
            try:
                negative=bridge_negative_post_detail(runtime,first)
                if negative is not None:out['bridgeNegativePost']=negative
            except Exception:pass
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

# Schema 2 is additive only: strip strictly validated new fields, then reuse the
# complete unchanged schema-1 scope, identity, manifest and payload checks.
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    base={'schema','phase','sourceSHA256','fixtureSHA256','native','pageQuery'}
    extra={'closeReason','initEval','didFinishCount','finishPath','cache'}
    if type(e) is not dict or set(e) not in (base|extra,base|extra|{'page'}):return None
    if type(e['schema']) is not int or e['schema']!=2:return None
    if type(e['closeReason']) is not str or e['closeReason'] not in {'NONE','JAVASCRIPT_ERROR','UNEXPECTED_NAVIGATION','OUTBOUND_SHAPE','OTHER','FRAME_SHAPE','MESSAGE_FIELDS','READY_SHAPE','READY_VOCAB','EMPTY_VOCAB','ACK_SHAPE','UNKNOWN_ACK','MESSAGE_SHAPE','MESSAGE_SEQUENCE','MESSAGE_RATE','BRIDGE_UNKNOWN_MESSAGE','BRIDGE_ERROR_MESSAGE'}:return None
    if type(e['initEval']) is not str or e['initEval'] not in {'NOT_CALLED','PENDING','OK','JS_EXCEPTION','PROCESS_TERMINATED','OTHER_WK','OTHER_DOMAIN'}:return None
    if type(e['didFinishCount']) is not int or not 0<=e['didFinishCount']<=3:return None
    if type(e['finishPath']) is not str or e['finishPath'] not in {'NONE','INDEX','FRAME','OTHER'}:return None
    cache=e['cache']
    if type(cache) is not dict or set(cache)!={'TOP','CHILD'}:return None
    bounded={}
    for scope in ('TOP','CHILD'):
        record=cache[scope]
        if type(record) is not dict:return None
        if set(record)=={'observation'} and record['observation']=='NOT_OBSERVED' and type(record['observation']) is str:
            bounded[scope]={'observation':'NOT_OBSERVED'}
        elif set(record)=={'observation','state'} and type(record['observation']) is str and record['observation']=='OBSERVED':
            state=record['state']
            if type(state) is not dict or set(state)!=FIRST_FRAME_PAGE_BOOLS|{'error','csp'}:return None
            if not all(type(state[k]) is bool for k in FIRST_FRAME_PAGE_BOOLS):return None
            if type(state['error']) is not str or state['error'] not in {'NONE','SCRIPT','RESOURCE','REJECTION'}:return None
            if type(state['csp']) is not str or state['csp'] not in {'NONE','SCRIPT','FRAME','CONNECT','OTHER'}:return None
            bounded[scope]={'observation':'OBSERVED','state':{k:state[k] for k in sorted(FIRST_FRAME_PAGE_BOOLS|{'error','csp'})}}
        else:return None
    old={k:e[k] for k in base};old['schema']=1
    if 'page' in e:old['page']=e['page']
    projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=first_frame_detail(gate,projected,d)
    if validated is None:return None
    validated.update(schema=2,closeReason=e['closeReason'],initEval=e['initEval'],didFinishCount=e['didFinishCount'],finishPath=e['finishPath'],cache=bounded)
    return validated

# Keep both old validators byte-for-byte. Only schema-2 optional is intercepted.
_first_frame_detail_v2_base = first_frame_detail_v2
TICK_EVALUATE = set('NOT_CALLED PENDING OK JS_EXCEPTION PROCESS_TERMINATED OTHER_WK OTHER_DOMAIN'.split())
TICK_PHASES = {
    'TOP': set('TICK_ACCEPTED CHILD_TICK_POSTED CHILD_FRAME_ACCEPTED LAYOUT_VALIDATED EFFECTS_VALIDATED NATIVE_FRAME_POSTED'.split()),
    'CHILD': set('TICK_ACCEPTED STEP_ENTER STEP_RETURN LAYOUT_RETURN LAYOUT_VALIDATED EFFECTS_VALIDATED FRAME_POSTED'.split())}
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'tickDelivery' not in e:return _first_frame_detail_v2_base(gate,runtime,d)
    old=dict(e);tick=old.pop('tickDelivery');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_base(gate,projected,d)
    if validated is None:return None
    if type(tick) is not dict or set(tick)!={'schema','evaluate','TOP','CHILD'}:return None
    if type(tick['schema']) is not int or tick['schema']!=1 or type(tick['evaluate']) is not str or tick['evaluate'] not in TICK_EVALUATE:return None
    bounded={'schema':1,'evaluate':tick['evaluate']}
    for scope in ('TOP','CHILD'):
        r=tick[scope]
        if type(r) is not dict:return None
        if set(r)=={'observation'} and type(r['observation']) is str and r['observation']=='NOT_OBSERVED':
            bounded[scope]={'observation':'NOT_OBSERVED'}
        elif set(r)=={'observation','phase','fault'} and type(r['observation']) is str and r['observation']=='OBSERVED':
            if type(r['phase']) is not str or r['phase'] not in TICK_PHASES[scope] or type(r['fault']) is not str or r['fault'] not in {'NONE','CAUGHT'}:return None
            bounded[scope]=dict(r)
        else:return None
    validated['tickDelivery']=bounded
    return validated

# Preserve and call the complete current reader, including tickDelivery.
_first_frame_detail_v2_tick_delivery = first_frame_detail_v2
MAIN_RETURN_PATHS = set('CHILD_RATE CHILD_BOOTSTRAP CHILD_ENVELOPE CHILD_DISPOSE CHILD_DISPATCH CHILD_READY CHILD_FRAME_STATE CHILD_LAYOUT CHILD_EFFECTS CHILD_NATIVE_POST CHILD_ACK CHILD_ERROR CHILD_UNKNOWN'.split())
MAIN_RETURN_OTHER_SITES = set('RECEIVE_CATCH TICK_TIMER INIT_TIMER COMMAND_TIMER WINDOW_ERROR WINDOW_REJECTION OTHER_FAIL'.split())
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'mainReturn' not in e:return _first_frame_detail_v2_tick_delivery(gate,runtime,d)
    old=dict(e);record=old.pop('mainReturn');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_tick_delivery(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or type(record.get('schema')) is not int or record['schema']!=1:return None
    if set(record)=={'schema','observation'} and type(record['observation']) is str and record['observation']=='NOT_OBSERVED':
        bounded={'schema':1,'observation':'NOT_OBSERVED'}
    elif set(record)=={'schema','observation','site','path'} and type(record['observation']) is str and record['observation']=='OBSERVED':
        site=record['site'];path=record['path']
        if type(site) is not str or type(path) is not str:return None
        if not (path in MAIN_RETURN_PATHS if site=='CHILD_CATCH' else site in MAIN_RETURN_OTHER_SITES and path=='NONE'):return None
        bounded=dict(record)
    else:return None
    validated['mainReturn']=bounded
    return validated

# Preserve the complete current reader: tickDelivery AND mainReturn remain mandatory gates.
_first_frame_detail_v2_main_return = first_frame_detail_v2
TICK_TRANSPORT_BUCKETS = {'U','D0','D1','D2','D3','D4'}
def _tick_transport_record(record,scope):
    if type(record) is not dict or type(record.get('observation')) is not str:return None
    if record=={'observation':'NOT_OBSERVED'}:return dict(record)
    if record['observation']!='OBSERVED':return None
    if scope=='TOP':
        if set(record)!={'observation','other','seen','reject','pass','cut','atCut'}:return None
        if any(type(record[k]) is not int or record[k] not in (0,1,2) for k in ('other','seen','reject','pass')):return None
        if not any(record['reject']==a and record['pass']==b and record['seen']==min(2,a+b) for a in range(3) for b in range(3)):return None
        if type(record['cut']) is not str or record['cut'] not in {'TIMER','FAIL','SUCCESS'} or type(record['atCut']) is not str or record['atCut'] not in TICK_TRANSPORT_BUCKETS:return None
    else:
        if set(record)!={'observation','step','pre','call','post'}:return None
        if any(type(record[k]) is not str or record[k] not in TICK_TRANSPORT_BUCKETS for k in ('step','pre','call')):return None
        if type(record['post']) is not str or record['post'] not in {'NOT_ENTERED','ENTERED','RETURNED','U'}:return None
        if record['post']=='NOT_ENTERED' and (record['pre']!='U' or record['call']!='U'):return None
        if record['post']=='ENTERED' and record['call']!='U':return None
        if record['post']=='U' and any(record[k]!='U' for k in ('step','pre','call')):return None
    return dict(record)
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'tickTransport' not in e:return _first_frame_detail_v2_main_return(gate,runtime,d)
    old=dict(e);record=old.pop('tickTransport');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_main_return(gate,projected,d)
    if validated is None or type(record) is not dict or set(record)!={'schema','TOP','CHILD'} or type(record.get('schema')) is not int or record['schema']!=1:return None
    top=_tick_transport_record(record['TOP'],'TOP');child=_tick_transport_record(record['CHILD'],'CHILD')
    if top is None or child is None:return None
    if top.get('observation')=='OBSERVED':
        main=validated.get('mainReturn',{})
        if top['cut']=='TIMER' and (main.get('observation')!='OBSERVED' or main.get('site')!='TICK_TIMER'):return None
        if top['cut']=='FAIL' and main.get('observation')=='OBSERVED' and main.get('site')=='TICK_TIMER':return None
        if top['cut']=='SUCCESS' and main.get('observation')=='OBSERVED':return None
    validated['tickTransport']={'schema':1,'TOP':top,'CHILD':child}
    return validated

# Capture the complete published reader, including tickDelivery/mainReturn/tickTransport.
_first_frame_detail_v2_tick_transport = first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleDrawEntry' not in e:return _first_frame_detail_v2_tick_transport(gate,runtime,d)
    old=dict(e);record=old.pop('whaleDrawEntry');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_tick_transport(gate,projected,d)
    if validated is None or type(record) is not dict or set(record)!={'schema','CHILD'} or type(record.get('schema')) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    elif set(child)=={'observation','phase'} and child['observation']=='OBSERVED' and type(child['phase']) is str and child['phase']=='DRAW_ENTER':
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        if tick.get('observation')!='OBSERVED' or tick.get('phase') not in {'STEP_ENTER','STEP_RETURN','LAYOUT_RETURN','LAYOUT_VALIDATED','EFFECTS_VALIDATED','FRAME_POSTED'}:return None
        bounded=dict(child)
    else:return None
    validated['whaleDrawEntry']={'schema':1,'CHILD':bounded}
    return validated

# Called only with the complete existing first-frame reader's validated projection.
def bridge_negative_post_detail(runtime,validated_first):
    if type(runtime) is not dict or runtime.get('status')!='FAIL' or runtime.get('category')!='negative-post':return None
    if type(validated_first) is not dict or type(validated_first.get('schema')) is not int or validated_first['schema']!=2 or validated_first.get('phase')!='BRIDGE_NEGATIVE':return None
    record=runtime.get('bridgeNegativePost')
    if type(record) is not dict or set(record)!={'schema','negativeCase','domainBucket','codeBucket'}:return None
    if type(record['schema']) is not int or record['schema']!=1 or type(record['negativeCase']) is not int or not 0<=record['negativeCase']<=3:return None
    domain=record['domainBucket'];code=record['codeBucket']
    if type(domain) is not str or type(code) is not str:return None
    if domain=='WK':
        if code not in {'UNKNOWN','PROCESS_TERMINATED','WEBVIEW_INVALIDATED','JS_EXCEPTION','RESULT_UNSUPPORTED','INVALID_FRAME_TARGET','JS_APP_BOUND_DOMAIN','OTHER_WK'}:return None
    elif domain!='OTHER' or code!='NOT_WK':return None
    return {'schema':1,'negativeCase':record['negativeCase'],'domainBucket':domain,'codeBucket':code}

def _whale_draw_span_valid(x):
    if type(x) is not dict or set(x)!={"outcome","before","inside","after"}:return False
    if type(x["outcome"]) is not str or x["outcome"] not in {"E","R","T"}:return False
    if any(type(x[k]) is not str or x[k] not in {"U","D0","D1","D2","D3","D4"} for k in ("before","inside","after")):return False
    if x["outcome"]=="E" and (x["inside"]!="U" or x["after"]!="U"):return False
    if x["outcome"]=="T" and x["after"]!="U":return False
    return True

# Preserve the complete published reader, including safe_detail negative-post.
_first_frame_detail_v2_before_draw_span=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleDrawSpan' not in e:return _first_frame_detail_v2_before_draw_span(gate,runtime,d)
    old=dict(e);record=old.pop('whaleDrawSpan');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_draw_span(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','outcome','before','inside','after'} or child.get('observation')!='OBSERVED':return None
        value={k:v for k,v in child.items() if k!='observation'}
        if not _whale_draw_span_valid(value):return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{});transport=validated.get('tickTransport',{}).get('CHILD',{})
        if tick.get('observation')!='OBSERVED' or transport.get('observation')!='OBSERVED':return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED'):return None
        if tick.get('fault')=='NONE' and value['outcome']!='R':return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whaleDrawSpan']={'schema':1,'CHILD':bounded}
    return validated

# Strip only the new optional, then call the COMPLETE current schema-2 reader.
_first_frame_detail_v2_before_raster_call=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleRasterCall' not in e:return _first_frame_detail_v2_before_raster_call(gate,runtime,d)
    old=dict(e);record=old.pop('whaleRasterCall');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_raster_call(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','exit','span'} or child['observation']!='OBSERVED':return None
        if type(child['exit']) is not str or child['exit'] not in {'R','T'} or type(child['span']) is not str or child['span'] not in TICK_TRANSPORT_BUCKETS:return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        transport=validated.get('tickTransport',{}).get('CHILD',{})
        draw=validated.get('whaleDrawSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tick,transport,draw)):return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED'):return None
        if tick.get('fault')=='NONE' and child['exit']!='R':return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whaleRasterCall']={'schema':1,'CHILD':bounded}
    return validated

# Remove only this independent optional; preserve the entire current PNG/draw/tick reader.
_first_frame_detail_v2_before_context_attempt=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleContextAttempt' not in e:return _first_frame_detail_v2_before_context_attempt(gate,runtime,d)
    old=dict(e);record=old.pop('whaleContextAttempt');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_context_attempt(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','exit','span'} or child['observation']!='OBSERVED':return None
        if type(child['exit']) is not str or child['exit'] not in {'R','T'} or type(child['span']) is not str or child['span'] not in TICK_TRANSPORT_BUCKETS:return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        transport=validated.get('tickTransport',{}).get('CHILD',{})
        draw=validated.get('whaleDrawSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tick,transport,draw)):return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED'):return None
        if tick.get('fault')=='NONE' and child['exit']!='R':return None
        if child['exit']=='T' and draw.get('outcome')!='T':return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whaleContextAttempt']={'schema':1,'CHILD':bounded}
    return validated

# Remove only the tex optional, then run the COMPLETE current context/PNG reader.
_first_frame_detail_v2_before_tex_image_calls=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleTexImageCalls' not in e:return _first_frame_detail_v2_before_tex_image_calls(gate,runtime,d)
    old=dict(e);record=old.pop('whaleTexImageCalls');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_tex_image_calls(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','span'} or child['observation']!='OBSERVED':return None
        if type(child['span']) is not str or child['span'] not in TICK_TRANSPORT_BUCKETS:return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        transport=validated.get('tickTransport',{}).get('CHILD',{})
        draw=validated.get('whaleDrawSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tick,transport,draw)):return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED') or draw.get('outcome') not in {'R','T'}:return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whaleTexImageCalls']={'schema':1,'CHILD':bounded}
    return validated

# Remove ONLY the pre-upload optional; the entire existing tex/context/PNG/draw reader runs first.
_first_frame_detail_v2_before_pre_upload_span=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whalePreUploadSpan' not in e:return _first_frame_detail_v2_before_pre_upload_span(gate,runtime,d)
    old=dict(e);record=old.pop('whalePreUploadSpan');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_pre_upload_span(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','span'} or child['observation']!='OBSERVED':return None
        if type(child['span']) is not str or child['span'] not in TICK_TRANSPORT_BUCKETS:return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        transport=validated.get('tickTransport',{}).get('CHILD',{})
        draw=validated.get('whaleDrawSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tick,transport,draw)):return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED') or draw.get('outcome') not in {'R','T'}:return None
        tex=validated.get('whaleTexImageCalls',{}).get('CHILD',{})
        if tex.get('observation')!='OBSERVED':return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whalePreUploadSpan']={'schema':1,'CHILD':bounded}
    return validated

# Remove ONLY the shader-build optional; the entire existing tex/context/PNG/draw reader runs first.
_first_frame_detail_v2_before_shader_build_calls=first_frame_detail_v2
def first_frame_detail_v2(gate,runtime,d):
    if type(runtime) is not dict:return None
    e=runtime.get('firstFrameDiagnostic')
    if type(e) is not dict or 'whaleShaderBuildCalls' not in e:return _first_frame_detail_v2_before_shader_build_calls(gate,runtime,d)
    old=dict(e);record=old.pop('whaleShaderBuildCalls');projected=dict(runtime);projected['firstFrameDiagnostic']=old
    validated=_first_frame_detail_v2_before_shader_build_calls(gate,projected,d)
    if validated is None:return None
    if type(record) is not dict or set(record)!={'schema','CHILD'} or type(record['schema']) is not int or record['schema']!=1:return None
    child=record['CHILD']
    if type(child) is not dict or type(child.get('observation')) is not str:return None
    if child=={'observation':'NOT_OBSERVED'}:bounded=dict(child)
    else:
        if set(child)!={'observation','span'} or child['observation']!='OBSERVED':return None
        if type(child['span']) is not str or child['span'] not in TICK_TRANSPORT_BUCKETS:return None
        tick=validated.get('tickDelivery',{}).get('CHILD',{})
        transport=validated.get('tickTransport',{}).get('CHILD',{})
        draw=validated.get('whaleDrawSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tick,transport,draw)):return None
        if not (tick.get('fault')=='CAUGHT' or tick.get('phase')=='FRAME_POSTED') or draw.get('outcome') not in {'R','T'}:return None
        tex=validated.get('whaleTexImageCalls',{}).get('CHILD',{})
        preupload=validated.get('whalePreUploadSpan',{}).get('CHILD',{})
        if any(x.get('observation')!='OBSERVED' for x in (tex,preupload)):return None
        figures=runtime.get('figures')
        if type(figures) is not list or not figures or type(figures[-1]) is not dict or figures[-1].get('figureId')!='whale':return None
        bounded=dict(child)
    validated['whaleShaderBuildCalls']={'schema':1,'CHILD':bounded}
    return validated
