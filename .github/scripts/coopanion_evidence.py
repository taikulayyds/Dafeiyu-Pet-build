#!/usr/bin/env python3
"""Public strict validator for private Apple evidence; emits no untrusted text."""
import hashlib,json,re
IDS=['coo','whale','claude-chan','gpt-chan','gemini-chan','grok-chan']
NEG=['wrong-generation-ignored','sequence-zero-closes','unknown-type-closes','message-depth-closes','query','percent-path','unlisted-files-index','wrong-host','post-method','sha-mismatch','symlink','fragment','resource-file-budget']
def validate(d,build,runtime,env):
    from coopanion_channel import require,sha,encoded
    require(build.get('status')=='PASS_SCOPED_APPLE_SIMULATOR_NOT_DEVICE' and runtime.get('status')=='PASS_SCOPED')
    b=build['binding'];require(runtime['binding']==b)
    for key,val in {'sourceCommit':d['source_sha'],'builderCommit':env['GITHUB_SHA'],'runId':env['GITHUB_RUN_ID'],'nonce':d['nonce'],'filesSHA256':d['files_sha256'],'catalogSHA256':d['catalog_sha256']}.items():require(b.get(key)==val)
    expected={x['path'][8:]:x['sha256'] for x in d['files'] if x['path'].startswith('project/') and x['path'].endswith(('.m','.h'))}
    require(b['sources']==expected and len(expected)==7)
    fixture={x['path']:x['sha256'] for x in d['files'] if x['path'].startswith('fixture/') and x['path'].endswith(('.m','.h','.js'))}
    require(b['fixtureSHA256']==fixture)
    require(b['sourceLockSHA256']==next(x['sha256'] for x in d['files'] if x['path']=='SOURCE-LOCK.json'))
    require(build['build']['status']=='PASS_APPLE_COMPILE_LINK_SIGN')
    arch=build['build']['architectures'];require([a['arch'] for a in arch]==['arm64','arm64e'] and all(a['signedLoadCommand'] is True and a['arm64eRuntimePACProven'] is False for a in arch))
    require(build['simulatorBuild']['status']=='PASS' and build['runtime']['status']=='PASS_SCOPED')
    require(build['fixtureInjection']['resourcesMUnchanged'] is True)
    figures=runtime['figures'];require([x['figureId'] for x in figures]==IDS)
    summaries=[]
    for i,f in enumerate(figures):
        words=f['readyWords'];require(0<len(words)<=1000 and all(isinstance(w,str) and 0<len(w)<=128 for w in words))
        require(words==sorted(set(words)) and sha(('\n'.join(words)).encode())==f['readyWordsSHA256'])
        policy=d['runtimeFigures'][IDS[i]]
        require(len(words)==policy['words'] and f['readyWordsSHA256']==policy['wordsSHA256'] and f['initialScheme']==policy['initialScheme'])
        commands=f['commands']; require(len(commands)==3)
        request_ids=[];acks=[]
        for j,(x,expected) in enumerate(zip(commands, [('word','wave',True),('word','happy',True),('scheme',policy['sampleScheme'],i!=0)])):
            channel,identifier,accepted=expected
            require(x['channel']==channel and x['id']==identifier and x['accepted'] is accepted and x['expected'] is accepted and type(x['framesBefore']) is int and x['framesBefore']==3*(j+1))
            require(isinstance(x['requestId'],str) and re.fullmatch('[A-Za-z0-9_.-]{1,96}',x['requestId']) and type(x['ackSeq']) is int and x['ackSeq']>0)
            request_ids.append(x['requestId']);acks.append(x['ackSeq'])
        require(len(set(request_ids))==3 and acks==sorted(set(acks)))
        seq=f['frameSequences'];require(len(seq)==12 and all(type(s) is int and s>0 for s in seq) and seq==sorted(set(seq)))
        require(all(seq[3*j+2]<acks[j]<seq[3*j+3] for j in range(3)))
        require(f['frames']==12 and all(f[x] is True for x in ('opaqueChild','bodyDisposeObserved','subframeRejected','webReleased')))
        if i:require(f['render']['webgl'] is True and f['render']['alpha']>0)
        snap=f['snapshot'];require(snap['name']=='%02d.png'%i and re.fullmatch('[0-9a-f]{64}',snap['sha256']) and 0<snap['bytes']<=524288 and snap['nonwhite64']>=4)
        summaries.append({'figureId':IDS[i],'words':len(words),'wordsSHA256':f['readyWordsSHA256'],'frames':12,'commands':3,'snapshotSHA256':snap['sha256']})
    negatives=runtime['negatives'];require(len(negatives)==13 and len({n['case'] for n in negatives})==13 and {n['case'] for n in negatives}==set(NEG) and all(n['pass'] is True for n in negatives))
    return {'figures':summaries,'negatives':NEG,'notProven':['SpringBoard','device','real-PDWRigView-ABI','full-vocabulary','DEB-installation','release-readiness','unimplemented-runtime-negative-categories']}
