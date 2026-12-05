"""Finite public SDK header IDs and diagnostic enums; no raw text output."""
import pathlib
import re

# Public Apple SDK basenames only. IDs are stable 1-based, 0 means unknown.
HEADERS = ('TargetConditionals.h', 'Availability.h', 'AvailabilityInternal.h',
 'AvailabilityMacros.h', 'AvailabilityVersions.h', 'sys/cdefs.h', 'sys/_types.h',
 'sys/types.h', '_types.h', 'CFBase.h', 'CFAvailability.h', 'CFString.h',
 'CFPreferences.h', 'CoreFoundation.h', 'NSObjCRuntime.h', 'NSObject.h',
 'NSZone.h', 'NSException.h', 'NSString.h', 'Foundation.h', 'UIKit.h',
 'UIKitDefines.h', 'UIResponder.h', 'UIApplication.h', 'UIView.h',
 'UIViewController.h', 'UIWindow.h', 'UIGeometry.h', 'CGBase.h',
 'CGGeometry.h', 'CoreGraphics.h', 'objc.h', 'runtime.h', 'message.h',
 'objc-api.h', 'NSObject.h', 'dispatch.h', 'dispatch/base.h', 'dispatch/object.h',
 'dispatch/queue.h', 'os/base.h', 'os/object.h', 'os/availability.h', 'pthread.h',
 'time.h', 'stdlib.h', 'stdio.h', 'stdint.h', 'stddef.h', 'machine/_types.h',
 'arm/_types.h', 'i386/_types.h', 'simd.h', 'vector_types.h', 'module.modulemap',
 'CFNotificationCenter.h', 'NSFileManager.h', 'NSAttributedString.h',
 'NSItemProvider.h', 'NSLocale.h', 'NSGeometry.h', 'UIAccessibility.h',
 'UIFocus.h', 'UITraitCollection.h', 'UIScene.h', 'UIAction.h', 'UIControl.h')
# Only error-class IDs, not diagnostic contents, leave private staging.
KINDS = (
 r'(?i)unsupported architecture', r'(?i)unsupported platform|target.*not supported',
 r'(?i)SDK.*not support|deployment target', r'file not found',
 r'unknown type name', r'use of undeclared identifier', r'expected identifier',
 r"expected ';'", r"expected '\)'", r'expected expression', r'expected',
 r'redefinition|conflicting types', r'is unavailable|only available',
 r'incompatible|cannot initialize', r'nullability|ownership',
 r'pointer authentication|ptrauth', r'module|include',
 r'(?i)requires|must be|cannot|not allowed',
)
# Small fixed lexical hints, encoded as a bounded bitmask, not string fragments.
WORDS = ('architecture', 'simulator', 'iOS', 'macOS', 'arm64', 'x86_64',
 '__int128', '__ptrauth', '__declspec', '__builtin', 'Swift', 'swift',
 'API_AVAILABLE', 'API_UNAVAILABLE', 'API_DEPRECATED', 'CF_SWIFT',
 'NS_SWIFT', 'TARGET_OS', 'MAC_OS_X', 'IPHONE', 'Foundation',
 'CoreFoundation', 'UIKit', 'Preferences')

def describe(lines):
    details = []
    for line in lines:
        m = re.fullmatch(r'/Applications/[^\r\n]+/iPhoneSimulator[0-9.]*\.sdk/([^\r\n]+):([0-9]{1,5}):([0-9]{1,5}): (?:fatal )?error: (.{1,4096})', line)
        if not m:
            continue
        rel, number, column, message = m.groups()
        if not 1 <= int(number) <= 65535 or not 1 <= int(column) <= 10000:
            continue
        ident = 0
        # Longest suffix avoids a generic _types.h hiding machine/_types.h.
        matches = [(len(name), i) for i, name in enumerate(HEADERS, 1)
                   if rel == name or rel.endswith('/'+name)]
        if matches:
            ident = max(matches)[1]
        kind = next((i for i, pattern in enumerate(KINDS, 1) if re.search(pattern, message)), 0)
        mask = sum(1 << i for i, word in enumerate(WORDS) if word in message)
        # Unknown header + unknown kind preserve the prior generic classification.
        if not ident and not kind:
            continue
        detail = f'h-{ident}-n-{int(number)}-k-{kind}-m-{mask}'
        if detail not in details:
            details.append(detail)
        if len(details) == 4:
            break
    return ('-d-' + '-d-'.join(details)) if details else ''
