"""Synthetic public projection tests only; not signing, sealed-lock or Apple evidence."""
import copy
import hashlib
import json
import unittest
from unittest.mock import patch

import coopanion_failure as public

# Public vocabulary, deliberately independent of implementation constants.
SOURCES = {
    'GATE': 'build-tools/apple_gate.py',
    'DIAGNOSTICS': 'build-tools/fixture_sign_diagnostics.py',
    'FIXTURE': 'fixture/Fixture.m',
    'PATHS': 'fixture/PetDFYCoopanionPaths.h',
    'PROBE': 'fixture/probe.js',
    'FIXTURE_SUMS': 'fixture/SHA256SUMS.json',
    'SOURCE_LOCK': 'SOURCE-LOCK.json',
}
CHECKS = (
    'bundleDirectory', 'executableRegular', 'infoDictionary',
    'infoExecutableMatches', 'infoIdentifierMatches', 'infoPackageAPPL',
    'resourcesDirectory', 'resourceIndexMatches', 'catalogMatches',
    'probeMatches', 'bindingMatches', 'topLevelExpected',
)
CATEGORIES = (
    'UNKNOWN', 'BUNDLE_FORMAT', 'RESOURCE_DETRITUS', 'UNSIGNED_OBJECT',
    'SEALED_RESOURCE', 'MODIFIED_SIGNATURE', 'SIGNING_INTERNAL',
)
MARKER = 'SYNTHETIC_DO_NOT_EXPORT_41b6'


def synthetic_digest(label):
    return hashlib.sha256(('synthetic public fixture: ' + label).encode()).hexdigest()


class FixtureSignProjectionTests(unittest.TestCase):
    def setUp(self):
        sources = {key: synthetic_digest(key) for key in SOURCES}
        # These are in-memory synthetic binding tokens, never a release lock.
        self.d = {
            'source_sha': 'a' * 40, 'nonce': synthetic_digest('test-only nonce'),
            'files_sha256': synthetic_digest('index'),
            'catalog_sha256': synthetic_digest('catalog'),
            'files': [{'path': path, 'sha256': sources[key]}
                      for key, path in SOURCES.items()],
        }
        self.env = {'GITHUB_SHA': 'b' * 40, 'GITHUB_RUN_ID': '123'}
        self.gate = {
            'binding': {
                'sourceCommit': self.d['source_sha'],
                'builderCommit': self.env['GITHUB_SHA'], 'runId': '123',
                'nonce': self.d['nonce'],
                'filesSHA256': self.d['files_sha256'],
                'catalogSHA256': self.d['catalog_sha256'],
                'sourceLockSHA256': sources['SOURCE_LOCK'],
                'fixtureSHA256': {SOURCES[k]: sources[k]
                                  for k in ('FIXTURE', 'PATHS', 'PROBE')},
            },
            'failure': {'phase': 'SIMULATOR_BUILD', 'category': 'SUBPROCESS'},
            'subprocessFailure': {
                'commandID': 'fixture-sign', 'category': 'EXIT_NONZERO', 'exitCode': 1,
            },
            'fixtureSignEvidence': {
                'schema': 1, 'observation': 'AFTER_FAILED_SIGN',
                'category': 'BUNDLE_FORMAT', 'sourceSHA256': sources,
                'executableSHA256': synthetic_digest('executable'),
                'checks': {key: i % 2 == 0 for i, key in enumerate(CHECKS)},
            },
        }
        self.original = {
            'apple_phase': 'SIMULATOR_BUILD', 'apple_category': 'SUBPROCESS',
            'commandID': 'fixture-sign', 'exitCode': 1,
            'subprocessCategory': 'EXIT_NONZERO',
        }

    def project(self, gate=None, manifest=None):
        result = public.safe_detail(
            self.gate if gate is None else gate, {},
            self.d if manifest is None else manifest, self.env)
        text = json.dumps(result, sort_keys=True)
        self.assertNotIn(MARKER, text)
        self.assertNotIn('/synthetic/private/', text)
        return result

    def reject(self, gate=None, manifest=None):
        self.assertEqual(self.project(gate, manifest), self.original)

    def test_valid_exact_twelve_booleans_seven_sources(self):
        self.assertEqual(len(CHECKS), 12)
        self.assertEqual(len(SOURCES), 7)
        for category in CATEGORIES:
            for flags in (None, True, False):
                with self.subTest(category=category, flags=flags):
                    gate = copy.deepcopy(self.gate)
                    evidence = gate['fixtureSignEvidence']
                    evidence['category'] = category
                    if flags is not None:
                        evidence['checks'] = dict.fromkeys(CHECKS, flags)
                    result = self.project(gate)
                    self.assertEqual(result, dict(self.original, fixtureSignEvidence=evidence))
                    self.assertIsNot(result['fixtureSignEvidence'], evidence)
                    self.assertIsNot(result['fixtureSignEvidence']['checks'], evidence['checks'])
                    self.assertIsNot(result['fixtureSignEvidence']['sourceSHA256'], evidence['sourceSHA256'])

    def test_wrong_outer_and_optional_bindings(self):
        for key in ('sourceCommit', 'builderCommit', 'runId', 'nonce',
                    'filesSHA256', 'catalogSHA256'):
            with self.subTest(binding=key):
                gate = copy.deepcopy(self.gate)
                gate['binding'][key] = MARKER
                self.assertEqual(self.project(gate), {})
        gate = copy.deepcopy(self.gate)
        gate['binding']['sourceLockSHA256'] = synthetic_digest('wrong lock')
        self.reject(gate)
        for key in ('FIXTURE', 'PATHS', 'PROBE'):
            with self.subTest(fixture=key):
                gate = copy.deepcopy(self.gate)
                gate['binding']['fixtureSHA256'][SOURCES[key]] = synthetic_digest('wrong fixture')
                self.reject(gate)
        for value in (None, [], {}, MARKER):
            gate = copy.deepcopy(self.gate)
            gate['binding']['fixtureSHA256'] = value
            self.reject(gate)

    def test_schema_types_category_and_executable_digest(self):
        mutations = {
            'schema': (True, False, 0, 2, 1.0, '1', None),
            'observation': (MARKER, None, [], True),
            'category': (MARKER, None, [], True),
            'executableSHA256': (None, [], True, 'a' * 63, 'a' * 65,
                                 'A' * 64, 'z' * 64, MARKER),
            'checks': (None, [], True, MARKER),
            'sourceSHA256': (None, [], True, MARKER),
        }
        for field, values in mutations.items():
            for value in values:
                with self.subTest(field=field, value_type=type(value).__name__):
                    gate = copy.deepcopy(self.gate)
                    gate['fixtureSignEvidence'][field] = value
                    self.reject(gate)
        for value in (None, [], True, MARKER, {}):
            gate = copy.deepcopy(self.gate)
            gate['fixtureSignEvidence'] = value
            self.reject(gate)

    def test_strict_boolean_checks_and_unknown_fields(self):
        for key in CHECKS:
            for value in (0, 1, 'true', None, [], {}):
                with self.subTest(check=key, value_type=type(value).__name__):
                    gate = copy.deepcopy(self.gate)
                    gate['fixtureSignEvidence']['checks'][key] = value
                    self.reject(gate)
        for field in ('checks', 'sourceSHA256'):
            gate = copy.deepcopy(self.gate)
            gate['fixtureSignEvidence'][field]['unknownField'] = MARKER
            self.reject(gate)
            for key in self.gate['fixtureSignEvidence'][field]:
                gate = copy.deepcopy(self.gate)
                del gate['fixtureSignEvidence'][field][key]
                self.reject(gate)
        for field in self.gate['fixtureSignEvidence']:
            gate = copy.deepcopy(self.gate)
            del gate['fixtureSignEvidence'][field]
            self.reject(gate)
        gate = copy.deepcopy(self.gate)
        gate['fixtureSignEvidence']['stderr'] = MARKER
        self.reject(gate)

    def test_every_source_digest_and_manifest_fail_closed(self):
        for key in SOURCES:
            for value in (synthetic_digest('wrong'), None, True, [],
                          'a' * 63, 'A' * 64, 'z' * 64, MARKER):
                with self.subTest(source=key, value_type=type(value).__name__):
                    gate = copy.deepcopy(self.gate)
                    gate['fixtureSignEvidence']['sourceSHA256'][key] = value
                    self.reject(gate)
            manifest = copy.deepcopy(self.d)
            manifest['files'] = [r for r in manifest['files'] if r['path'] != SOURCES[key]]
            self.reject(manifest=manifest)
            for value in (synthetic_digest('wrong'), None, True, 'A' * 64):
                manifest = copy.deepcopy(self.d)
                for record in manifest['files']:
                    if record['path'] == SOURCES[key]:
                        record['sha256'] = value
                self.reject(manifest=manifest)
        files = self.d['files']
        for value in (None, {}, [], files + [files[0]], files * 20,
                      files + [{'path': [], 'sha256': MARKER}], files + [None]):
            self.reject(manifest=dict(self.d, files=value))

    def test_failed_sign_scope_exit_integer_not_boolean(self):
        for code in (-255, -1, 1, 255):
            gate = copy.deepcopy(self.gate)
            gate['subprocessFailure']['exitCode'] = code
            result = self.project(gate)
            self.assertEqual(result['fixtureSignEvidence'], gate['fixtureSignEvidence'])
            self.assertEqual(result['exitCode'], code)
        for code in (True, False, None, '1', 1.0, 0, -256, 256):
            with self.subTest(exit_type=type(code).__name__, code=code):
                gate = copy.deepcopy(self.gate)
                gate['subprocessFailure']['exitCode'] = code
                result = self.project(gate)
                self.assertNotIn('fixtureSignEvidence', result)
                self.assertEqual(result['apple_category'], 'SUBPROCESS')
                self.assertEqual(result['apple_phase'], 'SIMULATOR_BUILD')
                if type(code) is int and -255 <= code <= 255:
                    self.assertEqual(result, dict(self.original, exitCode=code))
                else:
                    self.assertEqual(result, {'apple_phase': 'SIMULATOR_BUILD',
                                              'apple_category': 'SUBPROCESS'})
        for field, values in (('commandID', ('fixture-build', 'fixture-verify')),
                              ('category', ('TIMEOUT', 'SPAWN'))):
            for value in values:
                gate = copy.deepcopy(self.gate)
                gate['subprocessFailure'][field] = value
                result = self.project(gate)
                self.assertNotIn('fixtureSignEvidence', result)
                self.assertEqual(result['apple_category'], 'SUBPROCESS')
        for field, value in (('phase', 'NATIVE_ARM64'),
                             ('category', 'SUBPROCESS_TIMEOUT')):
            gate = copy.deepcopy(self.gate)
            gate['failure'][field] = value
            result = self.project(gate)
            self.assertNotIn('fixtureSignEvidence', result)
            self.assertEqual(result['apple_' + field], value)
            self.assertEqual(result['subprocessCategory'], 'EXIT_NONZERO')

    def test_privacy_ignores_synthetic_unbounded_text(self):
        gate = copy.deepcopy(self.gate)
        text = '/synthetic/private/' + MARKER
        gate['stderr'] = text
        gate['privatePath'] = text
        gate['failure']['message'] = text
        gate['subprocessFailure']['raw'] = text
        gate['subprocessFailure']['stderr'] = text
        self.assertEqual(self.project(gate),
                         dict(self.original, fixtureSignEvidence=gate['fixtureSignEvidence']))
        for field in ('stderr', 'privatePath', 'message', 'unknownField'):
            changed = copy.deepcopy(gate)
            changed['fixtureSignEvidence'][field] = text
            self.reject(changed)

    def test_missing_optional_or_projection_exception_preserves_subprocess(self):
        gate = copy.deepcopy(self.gate)
        del gate['fixtureSignEvidence']
        self.reject(gate)
        with patch.object(public, 'fixture_sign_detail', side_effect=RuntimeError(MARKER)):
            self.reject()


if __name__ == '__main__':
    unittest.main()
