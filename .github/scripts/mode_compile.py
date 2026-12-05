"""Fixed, bounded clang/link classification; never returns private strings."""
import os
import pathlib
import re
import stat

MAX_LOG = 4 * 1024 * 1024
# Numeric IDs refer only to reviewed project paths, never to arbitrary paths.
FILES = {
    'preferences/tests/native_mode/main.m': 1,
    'preferences/source/PetDFYAddonRootListController.m': 2,
    'preferences/source/PetDFYAddonMode.h': 3,
    'preferences/source/PetDFYAddonRootListController.h': 4,
    'preferences/include/Preferences/PSSpecifier.h': 5,
}

def classify_log(project, log_path):
    """Called only after immutable phase/source/manifest validation."""
    fallback = 'native-mode-compile-unknown'
    try:
        p = pathlib.Path(log_path)
        fd = os.open(p, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_LOG:
                return fallback
            data = f.read(MAX_LOG + 1)
        if len(data) > MAX_LOG or len(data) != info.st_size or b'\x00' in data:
            return fallback
        text = data.decode('utf-8', errors='strict')
        lines = [line for line in text.splitlines() if len(line) <= 8192]
        # Match diagnostic prefixes, not arbitrary substrings in printed source.
        for line in lines:
            if re.fullmatch(r"ld: framework ['\"]?Preferences['\"]? not found", line):
                return 'native-mode-compile-preferences-not-found'
            if (line.startswith('ld: ') and 'Preferences' in line
                    and 'not an allowed client' in line):
                return 'native-mode-compile-preferences-client-denied'
            if (line.startswith('ld: ') and 'building for' in line
                    and ('built for' in line or 'linking in' in line)):
                return 'native-mode-compile-link-platform'
        if any(re.fullmatch(r'Undefined symbols for architecture (?:arm64|x86_64):', l) for l in lines):
            return 'native-mode-compile-undefined-symbols'
        root = pathlib.Path(project)
        locations = {}
        for name, ident in FILES.items():
            q = root / name
            if q.is_symlink() or not q.is_file():
                continue
            locations[str(q)] = (ident, len(q.read_bytes().splitlines()))
        for line in lines:
            match = re.fullmatch(r'(.+):([0-9]{1,5}):([0-9]{1,5}): (?:fatal )?error: (.{1,4096})', line)
            if not match:
                continue
            path, number, column, message = match.groups()
            number = int(number)
            if path in locations:
                ident, count = locations[path]
                if not 1 <= number <= min(count, 10000) or not 1 <= int(column) <= 10000:
                    return fallback
                kind = 'source-error'
                if 'no visible @interface' in message or 'no known class method for selector' in message:
                    kind = 'source-selector'
                elif 'undeclared' in message or 'unknown type name' in message:
                    kind = 'source-declaration'
                elif 'incompatible' in message or 'cannot initialize' in message:
                    kind = 'source-type'
                return f'native-mode-compile-{kind}-file-{ident}-line-{number}'
            if re.fullmatch(r'/Applications/[^\r\n]+/iPhoneSimulator[0-9.]*\.sdk/[^\r\n]+', path):
                from sdk_compile import describe
                return 'native-mode-compile-sdk-error' + describe(lines)
        if any(l.startswith('ld: ') for l in lines):
            return 'native-mode-compile-link-other'
        if any(re.fullmatch(r'clang: error: .{1,4096}', l) for l in lines):
            return 'native-mode-compile-driver-error'
        return fallback
    except Exception:
        return fallback
