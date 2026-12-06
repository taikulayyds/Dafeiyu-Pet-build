"""Explicitly synthetic public boundary fixtures; never Apple evidence."""
import copy
from coopanion_channel import sha
from coopanion_evidence import IDS,NEG
def sample():
 d={'source_sha':'a'*40,'nonce':'b'*64,'files_sha256':'c'*64,'catalog_sha256':'d'*64,'files':[{'path':'project/x%d.h'%i,'sha256':'e'*64} for i in range(7)]+[{'path':'fixture/test.m','sha256':'f'*64},{'path':'SOURCE-LOCK.json','sha256':'0'*64}],'runtimeFigures':{}}
 env={'GITHUB_SHA':'f'*40,'GITHUB_RUN_ID':'123'}
 bind={'sourceCommit':d['source_sha'],'builderCommit':env['GITHUB_SHA'],'runId':'123','nonce':d['nonce'],'filesSHA256':d['files_sha256'],'catalogSHA256':d['catalog_sha256'],'sources':{'x%d.h'%i:'e'*64 for i in range(7)},'fixtureSHA256':{'fixture/test.m':'f'*64},'sourceLockSHA256':'0'*64}
 build={'status':'PASS_SCOPED_APPLE_SIMULATOR_NOT_DEVICE','binding':bind,'build':{'status':'PASS_APPLE_COMPILE_LINK_SIGN','architectures':[{'arch':a,'signedLoadCommand':True,'arm64eRuntimePACProven':False} for a in ('arm64','arm64e')]},'simulatorBuild':{'status':'PASS'},'runtime':{'status':'PASS_SCOPED'},'fixtureInjection':{'resourcesMUnchanged':True}}
 runtime={'status':'PASS_SCOPED','binding':copy.deepcopy(bind),'negatives':[{'case':n,'pass':True} for n in NEG],'figures':[]}
 for i,id in enumerate(IDS):
  scheme='base' if i==0 else 'chatgpt' if i==1 else 'original-winter'
  d['runtimeFigures'][id]={'words':1,'wordsSHA256':sha(b'word'),'initialScheme':'base','sampleScheme':scheme}
  commands=[{'channel':c,'id':w,'accepted':e,'expected':e,'framesBefore':3*(j+1),'requestId':'r'+str(j),'ackSeq':(5,9,13)[j]} for j,(c,w,e) in enumerate([('word','wave',True),('word','happy',True),('scheme',scheme,i!=0)])]
  runtime['figures'].append({'figureId':id,'initialScheme':'base','readyWords':['word'],'readyWordsSHA256':sha(b'word'),'commands':commands,'frameSequences':[2,3,4,6,7,8,10,11,12,14,15,16],'frames':12,'opaqueChild':True,'bodyDisposeObserved':True,'subframeRejected':True,'webReleased':True,'render':{'webgl':True,'alpha':1},'snapshot':{'name':'%02d.png'%i,'sha256':'1'*64,'bytes':200,'nonwhite64':5}})
 return d,build,runtime,env
