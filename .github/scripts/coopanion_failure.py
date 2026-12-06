"""Fixed diagnostic vocabulary only; never return arbitrary private strings."""
PHASES=set('INPUT FREEZE RESOURCES PREREQUISITE NATIVE_ARM64 NATIVE_ARM64E SIMULATOR_BUILD SIMULATOR_PREREQUISITE SIMULATOR_RUN RUNTIME_VALIDATE POST_RESOURCE_VERIFY SIMULATOR_CLEANUP'.split())
CATEGORIES=set('OUTPUT_NOT_FRESH OUTPUT_SCOPE NONCE RUN_BINDING SOURCE_HASH APPLE_OR_ROOTHIDE_MISSING ROOTHIDE_HASH NOT_APPLE_CLANG MACHO SIGNATURE CONSTRUCTOR ROOTHIDE_LINK ENTRY_SYMBOL SUBPROCESS SUBPROCESS_TIMEOUT SUBPROCESS_SPAWN IOS_RUNTIME_OR_TYPE_MISSING SIM_UDID REQUIRE_ONE_BOOTED_IOS_SIM RUNTIME_NO_RECEIPT RUNTIME_BINDING WK_GATE_FAILED SIX_REQUIRED WORDS ACK TERMINAL WEBGL SCREENSHOT_PATH SCREENSHOT SCREENSHOT_BUDGET NEGATIVES POST_MUTATION POST_INDEX VALIDATION INTERRUPTED'.split())
RUNTIME=set('global-timeout stage-timeout resource-init bridge-class fixture-concurrent-tick sample-word-absent command-ack-mismatch opaque-or-subframe-negative webgl-empty snapshot snapshot-empty-or-budget dispose-frame-remains production-bridge-rejected wk-provisional wk-navigation webcontent-terminated negative-post bridge-negative resource-budget negative-resource-init scheme-negative-not-rejected'.split())
COMMANDS=set('clang-path clang-version device-sdk sim-sdk fixture-build fixture-sign fixture-verify sim-inventory sim-create sim-boot sim-bootstatus sim-devices sim-install sim-launch sim-container sim-app-container sim-shutdown sim-delete'.split())
for a in ('arm64','arm64e'):
    COMMANDS.update(a+'-'+s for s in ('link','sign','verify','deps','symbols','sections'))
    COMMANDS.update(a+'-'+a+'-'+s for s in ('PetDFYCoopanionMain','PetDFYCoopanionBridge','PetDFYCoopanionResources'))
FIGURES={'coo','whale','claude-chan','gpt-chan','gemini-chan','grok-chan'}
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
    if runtime.get('binding')==b and runtime.get('status')=='FAIL':
        if runtime.get('category') in RUNTIME:out['runtimeCategory']=runtime['category']
        fs=runtime.get('figures',[])
        if isinstance(fs,list) and 0<len(fs)<=6 and fs[-1].get('figureId') in FIGURES:
            out['figureId']=fs[-1]['figureId']
            seq=fs[-1].get('frameSequences',[])
            if isinstance(seq,list) and len(seq)<=12:out['framesObserved']=len(seq)
    return out
