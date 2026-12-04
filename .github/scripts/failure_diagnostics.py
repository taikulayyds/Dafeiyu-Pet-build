"""Fail-closed classifier for private native-fixture diagnostics.

Only fixed component/kind labels and bounded decimal source lines are returned.
"""
import pathlib,re

# Exact reviewed fixture source aliases; never echo a path from the log.
SOURCES = {
    'check_tts_ui_native.py': 'chat-ui-fixture',
    'check_tts_unified.py': 'unified-fixture',
}
LINE_PATTERNS = (
    re.compile(r'File ["\'][^"\']*/(check_tts_ui_native\.py|check_tts_unified\.py)["\'], line ([0-9]{1,6})(?:,|$)'),
    re.compile(r'(?:^|[/\\])(check_tts_ui_native\.py|check_tts_unified\.py):([0-9]{1,6})(?::|\b)'),
)

def classify(log_path, returncode=None):
    """Return safe enum tuple; any ambiguity collapses to unknown."""
    try:
        p = pathlib.Path(log_path)
        if p.stat().st_size > 128 * 1024 * 1024:
            return ('unknown', 0, 'unknown')
        text = p.read_text(errors='replace')
    except Exception:
        return ('unknown', 0, 'unknown')
    component, line = 'unknown', 0
    # Latest known traceback/diagnostic location is usually the failure site.
    for raw in text.splitlines():
        for pattern in LINE_PATTERNS:
            m = pattern.search(raw)
            if m:
                n = int(m.group(2))
                if 0 <= n <= 100000:
                    component, line = SOURCES[m.group(1)], n
    low = text.lower()
    if isinstance(returncode, int) and returncode < 0:
        kind = 'signal'
    elif re.search(r'undefined symbols? for architecture|ld: .*?(?:duplicate symbol|symbol\(s\) not found)|linker command failed', low):
        kind = 'link-error'
    elif re.search(r'(?m)^.*(?:fatal )?error:|clang: error:|compiler error:', text):
        kind = 'compile-error'
    elif re.search(r'assertionerror|assertion failed|nsassertion|assert\(.*?\) failed', low):
        kind = 'assertion'
    elif re.search(r'traceback \(most recent call last\):|uncaught exception|uncaught nsexception|unrecognized selector|terminating app due to uncaught', low):
        kind = 'uncaught-exception'
    else:
        kind = 'unknown'
    # Do not publish a guessed component when a diagnostic is otherwise unknown.
    if kind == 'unknown':
        return ('unknown', 0, 'unknown')
    return (component, line, kind)

def public_line(result):
    component, line, kind = result
    if component not in ('chat-ui-fixture', 'unified-fixture', 'unknown'):
        component, line, kind = 'unknown', 0, 'unknown'
    if kind not in ('compile-error', 'link-error', 'assertion', 'uncaught-exception', 'signal', 'unknown'):
        component, line, kind = 'unknown', 0, 'unknown'
    if not isinstance(line, int) or not 0 <= line <= 100000:
        component, line, kind = 'unknown', 0, 'unknown'
    return 'DFY_NATIVE_DIAGNOSTIC component=%s line=%d kind=%s' % (component, line, kind)
