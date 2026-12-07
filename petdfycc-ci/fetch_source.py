import os,json,urllib.request,base64,hashlib,pathlib,sys
E=json.loads(pathlib.Path(__file__).with_name('expected.json').read_text());root=pathlib.Path('private-source')

def need(ok,msg):
    if not ok:raise ValueError(msg)

def get(path,private=False):
    token=os.environ['SOURCE_REPO_TOKEN'] if private else os.environ['GITHUB_TOKEN']
    req=urllib.request.Request('https://api.github.com/'+path,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
    with urllib.request.urlopen(req,timeout=45) as r:return json.load(r)

def gates():
    need(os.environ['GITHUB_REPOSITORY']=='taikulayyds/Dafeiyu-Pet-build','repository')
    need(os.environ['GITHUB_REF']=='refs/heads/'+E['branch'],'branch')
    need(os.environ['SOURCE_SHA']==E['source_sha'],'source identity')
    need(get('repos/taikulayyds/Dafeiyu-Pet/git/ref/heads/main',True)['object']['sha']==E['private_main'],'private main drift')
    need(get('repos/taikulayyds/Dafeiyu-Pet-build/git/ref/heads/main')['object']['sha']==E['public_main'],'public main drift')
    wf=get('repos/taikulayyds/Dafeiyu-Pet/actions/workflows',True)['workflows']
    need(len(wf)==1 and wf[0]['id']==418806017 and wf[0]['state']=='disabled_manually','private workflow must stay disabled')
    own=get('repos/taikulayyds/Dafeiyu-Pet/actions/runs?branch='+E['branch']+'&per_page=1',True)
    need(own['total_count']==0,'private branch CI forbidden')
    need(get('repos/taikulayyds/Dafeiyu-Pet/git/ref/heads/'+E['branch'],True)['object']['sha']==E['source_sha'],'private source ref drift')

try:
    gates()
    if '--check-only' not in sys.argv:
        need(not root.exists(),'fresh source directory')
        c=get('repos/taikulayyds/Dafeiyu-Pet/git/commits/'+E['source_sha'],True)
        need(c['tree']['sha']==E['source_tree'],'source tree identity')
        tree=get('repos/taikulayyds/Dafeiyu-Pet/git/trees/'+E['source_tree']+'?recursive=1',True)
        need(not tree.get('truncated'),'complete source tree')
        actual={n['path']:n for n in tree['tree'] if n['type']!='tree'}
        need(set(actual)==set(E['files']),'exact source closure')
        root.mkdir()
        for name,rec in E['files'].items():
            rel=pathlib.PurePosixPath(name);need(not rel.is_absolute() and '..' not in rel.parts,'path traversal');node=actual[name]
            need(node['mode']=='100644' and node['type']=='blob' and node['sha']==rec['oid'],'blob mode/oid')
            blob=get('repos/taikulayyds/Dafeiyu-Pet/git/blobs/'+node['sha'],True);need(blob['encoding']=='base64','blob encoding');b=base64.b64decode(blob['content'])
            need(len(b)==rec['bytes'] and hashlib.sha256(b).hexdigest()==rec['sha256'],'source bytes')
            need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==rec['oid'],'git blob identity')
            dest=root/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
    print('PETDFYCC_SOURCE_GATES_PASS')
except Exception as e:
    p=pathlib.Path('ci-status');p.mkdir(exist_ok=True);(p/'fetch-failure.json').write_text(json.dumps({'status':'FAIL','stage':'SOURCE_GATES','category':type(e).__name__,'run_id':os.environ.get('GITHUB_RUN_ID')}));print('PETDFYCC_SOURCE_GATES_FAILED');raise SystemExit(1)
