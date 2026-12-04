"""Fail-closed classifier for private native-fixture diagnostics."""
import pathlib,re
SOURCES={'check_tts_ui_native.py':'chat-ui-fixture','ui.m':'chat-ui-fixture','tts_policy_fixture.c':'tts-policy-c-fixture','tts_unified_fixture.m':'tts-unified-objc-fixture','tts_config_fixture.m':'tts-config-objc-fixture','DFYAIVolcTTS.m':'volc-tts-production','DFYAITTSClient.m':'tts-client-production'}
APPLE_ASSERT=re.compile(r'Assertion failed: \([^\n]*\), function [^,\n]*, file (?:[^,\n]*/)?(tts_policy_fixture\.c|tts_unified_fixture\.m|tts_config_fixture\.m|DFYAIVolcTTS\.m|DFYAITTSClient\.m|ui\.m), line ([0-9]{1,6})\.')
C_ASSERT=re.compile(r'(?:^|\s)(?:[^\s:]+:)?(scripts/(?:tts_policy_fixture\.c|tts_unified_fixture\.m|tts_config_fixture\.m|DFYAIVolcTTS\.m|DFYAITTSClient\.m)):(\d{1,6}):[^\n]*Assertion .* failed\.')
PY_TRACE=re.compile(r'File ["\'][^"\']*/(check_tts_ui_native\.py|check_tts_unified\.py)["\'], line ([0-9]{1,6})(?:,|$)')
COMPILER=re.compile(r'(?:^|[/\\])(tts_policy_fixture\.c|tts_unified_fixture\.m|tts_config_fixture.m|DFYAIVolcTTS\.m|DFYAITTSClient\.m|ui\.m):([0-9]{1,6})(?::|\b)')
KIND_ASSERT=re.compile(r'assertionerror|assertion .*? failed|assertion failed|nsassertion|assert\(.*?\) failed',re.I)
KIND_LINK=re.compile(r'undefined symbols? for architecture|ld: .*?(?:duplicate symbol|symbol\(s\) not found)|linker command failed',re.I)
KIND_COMPILE=re.compile(r'(?:^|\s)(?:fatal )?error:|clang: error:|compiler error:',re.I)
KIND_EXCEPTION=re.compile(r'traceback \(most recent call last\):|uncaught exception|uncaught nsexception|unrecognized selector|terminating app due to uncaught',re.I)

def _location(text):
 matches=[]
 for raw in text.splitlines():
  for p in (APPLE_ASSERT,C_ASSERT):
   m=p.search(raw)
   if m:
    base=m.group(1).split('/')[-1];n=int(m.group(2))
    if base in SOURCES and 0<=n<=100000:matches.append((SOURCES[base],n,True))
 if matches:return matches[-1]
 matches=[]
 for raw in text.splitlines():
  for p in (COMPILER,PY_TRACE):
   m=p.search(raw)
   if m:
    base=m.group(1).split('/')[-1];n=int(m.group(2))
    if base in SOURCES and 0<=n<=100000:matches.append((SOURCES[base],n,False))
 return matches[-1] if matches else ('unknown',0,False)

def classify(log_path,returncode=None):
 try:
  p=pathlib.Path(log_path)
  if p.stat().st_size>128*1024*1024:return ('unknown',0,'unknown')
  text=p.read_text(errors='replace')
 except Exception:return ('unknown',0,'unknown')
 lines=text.splitlines();starts=[i for i,x in enumerate(lines) if x.startswith('+ ')]
 segment='\n'.join(lines[starts[-1]+1:]) if starts else text
 component,line,native=_location(segment)
 # A native inner assertion wins over Python check=True wrapper traceback lines.
 if component=='unknown' or (component=='unified-fixture' and line==9):
  inner=_location(text)
  if inner[2] or (inner[0]!='unknown' and inner[1]!=9):component,line,native=inner
 if isinstance(returncode,int) and returncode<0:kind='signal'
 elif KIND_LINK.search(segment):kind='link-error'
 elif KIND_COMPILE.search(segment):kind='compile-error'
 elif KIND_ASSERT.search(segment):kind='assertion'
 elif KIND_EXCEPTION.search(segment):kind='uncaught-exception'
 else:kind='unknown'
 return (component,line,kind) if kind!='unknown' else ('unknown',0,'unknown')

def public_line(result):
 component,line,kind=result
 if component not in set(SOURCES.values())|{'unknown'}:component,line,kind='unknown',0,'unknown'
 if kind not in ('compile-error','link-error','assertion','uncaught-exception','signal','unknown'):component,line,kind='unknown',0,'unknown'
 if type(line)is not int or not 0<=line<=100000:component,line,kind='unknown',0,'unknown'
 return 'DFY_NATIVE_DIAGNOSTIC component=%s line=%d kind=%s'%(component,line,kind)
