import re
import unittest
import sdk_compile as sdk

ROOT='/Applications/Xcode.app/Contents/Developer/Platforms/iPhoneSimulator.platform/Developer/SDKs/iPhoneSimulator26.5.sdk/'
def diag(path, message, line=12, col=2):
    return f'{ROOT}{path}:{line}:{col}: error: {message}'
class SDKTests(unittest.TestCase):
    def test_all_fixed_headers(self):
        for name in sdk.HEADERS:
            result=sdk.describe([diag('PUBLIC/'+name, 'expected expression')])
            self.assertRegex(result, r'^-d-h-[0-9]+-n-12-k-10-m-0$')
    def test_all_kinds(self):
        messages=('Unsupported architecture', 'target not supported', 'deployment target invalid',
          "'PUBLIC.h' file not found", "unknown type name 'PUBLIC'", "use of undeclared identifier 'PUBLIC'",
          'expected identifier', "expected ';'", "expected ')'", 'expected expression', 'expected PUBLIC',
          'redefinition of PUBLIC', 'PUBLIC is unavailable', 'incompatible PUBLIC', 'nullability PUBLIC',
          'pointer authentication PUBLIC', 'module PUBLIC', 'requires PUBLIC')
        self.assertEqual(len(messages), len(sdk.KINDS))
        for index, message in enumerate(messages,1):
            self.assertIn('-k-'+str(index)+'-m-', sdk.describe([diag('PUBLIC/CFBase.h', message)]))
    def test_hints_are_finite(self):
        message=' '.join(sdk.WORDS)
        r=sdk.describe([diag('PUBLIC/CFBase.h', message)])
        self.assertTrue(r.endswith('-m-'+str((1<<len(sdk.WORDS))-1)))
        self.assertNotIn('PRIVATE_TOKEN', sdk.describe([diag('PUBLIC/CFBase.h', 'PRIVATE_TOKEN')]))
    def test_four_unique_maximum(self):
        a=[diag('PUBLIC/CFBase.h','expected expression', i) for i in range(1,30)]
        result=sdk.describe(a+a)
        self.assertEqual(result.count('-d-'),4)
        self.assertLess(len(result),300)
    def test_duplicate_diagnostics(self):
        a=diag('PUBLIC/CFBase.h','expected expression')
        self.assertEqual(sdk.describe([a]*90).count('-d-'),1)
    def test_unknown_header_and_message_unchanged(self):
        self.assertEqual(sdk.describe([diag('PUBLIC/PRIVATE.h', 'PRIVATE')]),'')
    def test_unknown_header_known_kind(self):
        self.assertRegex(sdk.describe([diag('PUBLIC/PRIVATE.h','expected expression')]),r'^-d-h-0-n-12-k-10-m-0$')
    def test_path_and_prefix_spoofing(self):
        for line in ('prefix '+diag('PUBLIC/CFBase.h','expected expression'),diag('PUBLIC/CFBase.h','expected expression').replace('/Applications/','/PRIVATE/')):
            self.assertEqual(sdk.describe([line]),'')
    def test_numbers_bounded(self):
        for line,col in ((0,1),(65536,1),(1,0),(1,10001)):
            self.assertEqual(sdk.describe([diag('PUBLIC/CFBase.h','expected expression',line,col)]),'')
    def test_no_arbitrary_output(self):
        a=sdk.describe([diag('PRIVATE/CFBase.h','expected PRIVATE_TOKEN')])
        self.assertRegex(a,r'^-d-h-[0-9]+-n-12-k-11-m-0$')
        self.assertNotIn('PRIVATE',a)
    def test_longest_header_suffix(self):
        n=sdk.HEADERS.index('machine/_types.h')+1
        self.assertTrue(sdk.describe([diag('usr/include/machine/_types.h','expected expression')]).startswith('-d-h-'+str(n)+'-'))
    def test_fatal_error(self):
        line=diag('PUBLIC/CFBase.h','expected expression').replace(': error:',': fatal error:')
        self.assertRegex(sdk.describe([line]),r'^-d-h-10-n-12-k-10-m-0$')
if __name__=='__main__':unittest.main()
