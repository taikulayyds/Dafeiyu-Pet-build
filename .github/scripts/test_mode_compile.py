import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import mode_compile as compiler
import mode_phase as phase

class CompileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.log = self.root / 'private.log'
        locks = {}
        for name in compiler.FILES:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('synthetic approved line\n' * 20)
            locks[name] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.receipt = self.root / 'artifacts/mode-phase.json'
        self.receipt.parent.mkdir()
        self.row = dict(schema_version=1, phase='compile', status='RUNNING',
                        source_sha='a'*40, source_manifest_sha256='b'*64)
        self.write_row()
        self.patcher = patch.object(phase, 'LOCK', locks)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
    def write_row(self):
        self.receipt.write_text(json.dumps(self.row))
    def get(self, text=None):
        if text is not None:
            self.log.write_text(text)
        return phase.classify(self.root, 'a'*40, lambda p: 'b'*64, self.log)
    def test_preferences_missing(self):
        for text in ("ld: framework 'Preferences' not found\n", 'ld: framework Preferences not found\n'):
            self.assertEqual(self.get(text), 'native-mode-compile-preferences-not-found')
    def test_client_denied(self):
        self.assertEqual(self.get("ld: cannot link directly with 'PRIVATE/Preferences.tbd' because product being built is not an allowed client of it"), 'native-mode-compile-preferences-client-denied')
    def test_wrong_platform(self):
        self.assertEqual(self.get("ld: building for 'iOS-simulator', but linking in dylib (PRIVATE) built for 'iOS'"), 'native-mode-compile-link-platform')
    def test_undefined(self):
        self.assertEqual(self.get('Undefined symbols for architecture arm64:\n  "PRIVATE_SYMBOL", referenced from:\n'), 'native-mode-compile-undefined-symbols')
    def test_source_ids(self):
        for name, ident in compiler.FILES.items():
            self.assertEqual(self.get(f'{self.root/name}:7:2: error: PRIVATE text\n'), f'native-mode-compile-source-error-file-{ident}-line-7')
    def test_source_kinds(self):
        p = self.root / next(iter(compiler.FILES))
        for text, kind in [('no visible @interface PRIVATE', 'selector'), ('use of undeclared PRIVATE', 'declaration'), ('incompatible PRIVATE', 'type')]:
            self.assertEqual(self.get(f'{p}:3:1: error: {text}'), f'native-mode-compile-source-{kind}-file-1-line-3')
    def test_sdk_error(self):
        self.assertEqual(self.get('/Applications/Xcode.app/Contents/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator26.5.sdk/usr/include/PRIVATE.h:2:3: error: PRIVATE'), 'native-mode-compile-sdk-error')
    def test_other_linker(self):
        self.assertEqual(self.get('ld: PRIVATE failure'), 'native-mode-compile-link-other')
    def test_driver(self):
        self.assertEqual(self.get('clang: error: PRIVATE driver failure'), 'native-mode-compile-driver-error')
    def test_no_substring_spoofing(self):
        for text in ('PRIVATE ld: framework Preferences not found', '    ld: framework Preferences not found', 'source: NSLog(@"ld: framework Preferences not found");'):
            self.assertEqual(self.get(text), 'native-mode-compile-unknown')
    def test_location_bounds(self):
        p = self.root / next(iter(compiler.FILES))
        for line, col in ((0, 1), (21, 1), (1, 0), (1, 10001), (99999, 1)):
            self.assertEqual(self.get(f'{p}:{line}:{col}: error: PRIVATE'), 'native-mode-compile-unknown')
    def test_arbitrary_path_or_message_not_exposed(self):
        for text in ('/PRIVATE/secret.m:2:1: error: PRIVATE', 'PRIVATE_TOKEN and source\n', 'x'*8193):
            self.assertEqual(self.get(text), 'native-mode-compile-unknown')
    def test_log_sizes(self):
        for data in (b'', b'X'*(compiler.MAX_LOG+1), b'PRIVATE\x00', b'\xff'):
            self.log.write_bytes(data)
            self.assertEqual(self.get(), 'native-mode-compile-unknown')
    def test_log_symlink_directory_and_fifo(self):
        self.log.symlink_to(self.receipt)
        self.assertEqual(self.get(), 'native-mode-compile-unknown')
        self.log.unlink()
        self.log.mkdir()
        self.assertEqual(self.get(), 'native-mode-compile-unknown')
        self.log.rmdir()
        os.mkfifo(self.log)
        self.assertEqual(self.get(), 'native-mode-compile-unknown')
    def test_hash_gate_precedes_log(self):
        (self.root / next(iter(compiler.FILES))).write_text('changed')
        self.assertEqual(self.get("ld: framework Preferences not found"), 'native-mode-diagnostic-invalid')
    def test_manifest_and_source_gate_precede_log(self):
        for key in ('source_sha', 'source_manifest_sha256'):
            old = self.row[key]
            self.row[key] = 'c'*len(old)
            self.write_row()
            self.assertEqual(self.get('ld: framework Preferences not found'), 'native-mode-diagnostic-invalid')
            self.row[key] = old
    def test_noncompile_ignores_compile_log(self):
        self.row['phase'] = 'boot'
        self.write_row()
        self.assertEqual(self.get('ld: framework Preferences not found'), 'native-mode-boot-failed')
    def test_pass_skip_do_not_mask_later_failure(self):
        for status in ('PASS', 'SKIP'):
            self.row['status'] = status
            self.write_row()
            self.assertIsNone(self.get('ld: framework Preferences not found'))

if __name__ == '__main__':
    unittest.main()
