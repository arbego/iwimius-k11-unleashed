"""Narrow smali edits shared by the two stock-app builds."""
from pathlib import Path
import re

BASE = Path(__file__).resolve().parent
PREFERENCE = 'persist.sys.k11.quiet_mode'
BOOT_MARKER = 'sys.k11.quiet.restore_done'


def property_writer(source, descriptor):
    pattern = r'(?m)^\.method public static setProperty\(Ljava/lang/String;Ljava/lang/String;\)V\n.*?^\.end method'
    matches = list(re.finditer(pattern, source, re.S))
    if len(matches) != 1:
        raise ValueError('Expected one stock property setter')
    match = matches[0]
    method = match.group()
    calls = list(re.finditer(r'(?m)^    invoke-virtual \{[^\n]+\}, Ljava/lang/reflect/Method;->invoke\(Ljava/lang/Object;\[Ljava/lang/Object;\)Ljava/lang/Object;', method))
    if len(calls) != 1 or '.registers 9' not in method:
        raise ValueError('Unexpected stock property setter implementation')
    # Insert immediately after the successful original property write, inside
    # its existing exception handler. This reuses locals dead after that call.
    # The second call has a different key, so it cannot recurse again.
    addition = '''

    const-string v0, "yaber.silent.mode"
    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :k11_quiet_record_done
    const-string v0, "0"
    invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-nez v0, :k11_quiet_record
    const-string v0, "1"
    invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :k11_quiet_record_done
    :k11_quiet_record
    const-string v0, "persist.sys.k11.quiet_mode"
    invoke-static {v0, p1}, DESCRIPTOR->setProperty(Ljava/lang/String;Ljava/lang/String;)V
    :k11_quiet_record_done
'''.replace('DESCRIPTOR', descriptor)
    point = calls[0].end()
    method = method[:point] + addition + method[point:]
    return source[:match.start()] + method + source[match.end():]


def launcher_main(source):
    if 'k11RestoreQuietMode' in source:
        raise ValueError('Quiet Mode restore already patched')
    pattern = r'(?m)^\.method protected onResume\(\)V\n.*?^\.end method'
    matches = list(re.finditer(pattern, source, re.S))
    if len(matches) != 1 or matches[0].group().count('    return-void') != 1:
        raise ValueError('Unexpected stock onResume method')
    match = matches[0]
    call = '    invoke-direct {p0}, Lcom/yaber/tvlauncher/MainActivity;->k11RestoreQuietMode()V\n\n'
    method = match.group().replace('    return-void', call + '    return-void')
    return source[:match.start()] + method + source[match.end():] + '\n' + (BASE/'restore-quiet.smali').read_text()
