#!/usr/bin/env python3
"""Synthetic dependency-audit unit tests; never signed-artifact validation."""
import pathlib,struct,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import addon_channel as c

def macho(bridge=True, path=None, cmd=12, ordinal=7, weak=False, nordinal=7, nweak=False, fmt=1, duplicate=False, extra=None, duplicate_hook=False, missing_hook=False, duplicate_nlist=False):
    deps=list(c.CANONICAL_DEPENDENCIES)
    if duplicate: deps.append(deps[0])
    if extra: deps.append(extra)
    if bridge: deps.append(path or c.SUBSTRATE_PATH)
    commands=[]
    for dep in deps:
        raw=dep.encode()+b'\0'; size=(24+len(raw)+7)&~7
        commands.append(struct.pack('<II4I',cmd,size,24,0,0,0)+raw+b'\0'*(size-24-len(raw)))
    commands.append(struct.pack('<IIII',0x80000034,16,0,0))
    commands.append(struct.pack('<II4I',2,24,0,1 if bridge else 0,0,0))
    lc=b''.join(commands); end=32+len(lc)
    header=struct.pack('<IiiIIIII',0xfeedfacf,c.CPU_ARM64,0,6,len(commands),len(lc),0,0)
    # Header starts-in-image: no segment starts. One format-1 import by default.
    imports=32; count=(2 if duplicate_hook else 1) if bridge and not missing_hook else 0
    symbols=imports+count*4+(4 if count else 0)
    fix=struct.pack('<7I',0,28,imports,symbols,count,fmt,0)+struct.pack('<I',0)
    if count:
        fix+=struct.pack('<I',(ordinal&255)|(256 if weak else 0))*count
        fix+=bytes(symbols-(imports+count*4))+b'_MSHookMessageEx\0'
    fixoff=end; symoff=fixoff+len(fix); nsyms=(2 if duplicate_nlist else 1) if bridge and not missing_hook else 0; stroff=symoff+16*nsyms
    commands[-2]=struct.pack('<IIII',0x80000034,16,fixoff,len(fix))
    strings=b'\0_MSHookMessageEx\0' if nsyms else b''
    entry=struct.pack('<IBBHQ',1,1 if not nweak else 0x41,0,(nordinal<<8)|(0x40 if nweak else 0),0)
    nlist=entry*nsyms
    commands[-1]=struct.pack('<II4I',2,24,symoff,nsyms,stroff,len(strings))
    lc=b''.join(commands)
    header=struct.pack('<IiiIIIII',0xfeedfacf,c.CPU_ARM64,0,6,len(commands),len(lc),0,0)
    return header+lc+fix+nlist+strings

class DependencyAuditTests(unittest.TestCase):
    def test_exact_bridge_and_preferences(self):
        self.assertIn('Substrate',c._dependency_audit(macho(),True)['families'])
        self.assertNotIn('Substrate',c._dependency_audit(macho(False),False)['families'])

    def test_forbidden_names_and_commands(self):
        for path,cmd in (('/usr/lib/libsubstrate.dylib',12),('@rpath/libsubstrate.dylib',12),('@loader_path/libsubstrate.dylib',12),('/var/jb/usr/lib/libsubstrate.dylib',12),('/Library/Frameworks/CydiaSubstrate.framework/CydiaSubstrate',12),(c.SUBSTRATE_PATH,0x80000018)):
            with self.subTest(path=path,cmd=cmd),self.assertRaises(c.GateError):c._dependency_audit(macho(path=path,cmd=cmd),True)

    def test_chained_nlist_binding_and_weak_fail_closed(self):
        for kwargs in ({'ordinal':4},{'weak':True},{'nordinal':4},{'nweak':True},{'fmt':2}):
            with self.subTest(kwargs=kwargs),self.assertRaises(c.GateError):c._dependency_audit(macho(**kwargs),True)
        self.assertRaises(c.GateError,c._dependency_audit,macho(False),True)
        self.assertRaises(c.GateError,c._dependency_audit,macho(missing_hook=True),True)
        self.assertRaises(c.GateError,c._dependency_audit,macho(duplicate_nlist=True),True)

    def test_bounds_and_duplicate_dependencies_fail_closed(self):
        b=bytearray(macho());end=32+struct.unpack_from('<I',b,20)[0]
        # Import/symbol overlap and invalid lowest offset are rejected.
        fix=bytearray(b[end:]);struct.pack_into('<I',fix,8,20)
        bad=bytes(b[:end])+bytes(fix)
        self.assertRaises(c.GateError,c._dependency_audit,bad,True)
        duplicate=macho(duplicate=True)
        self.assertRaises(c.GateError,c._dependency_audit,duplicate,True)
        extra=macho(extra='/opt/extra.dylib')
        self.assertRaises(c.GateError,c._dependency_audit,extra,True)

    def test_import_name_table_and_duplicate_hook_rejected(self):
        b=bytearray(macho());end=32+struct.unpack_from('<I',b,20)[0]
        fixoff=end;struct.pack_into('<I',b,fixoff+12,0xffffffff)
        self.assertRaises(c.GateError,c._dependency_audit,bytes(b),True)
        self.assertRaises(c.GateError,c._dependency_audit,macho(duplicate_hook=True),True)

if __name__=='__main__':unittest.main(verbosity=2)
