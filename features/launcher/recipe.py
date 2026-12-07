from k11tools.common import K11Error
import re


def add_lifecycle_hooks(source):
    for name in ['onResume', 'onDestroy']:
        pattern = r'(?m)^\.method protected ' + name + r'\(\)V\n.*?^\.end method'
        matches = list(re.finditer(pattern, source, re.S))
        if len(matches) != 1 or matches[0].group().count('    return-void') != 1:
            raise K11Error('The stock launcher lifecycle method does not match: ' + name)
        match = matches[0]
        call = ('    invoke-static {p0}, Llocal/k11/stockapps/AppRow;->' + name +
                '(Landroid/app/Activity;)V\n\n')
        changed = match.group().replace('    return-void', call + '    return-void')
        source = source[:match.start()] + changed + source[match.end():]
    return source


def apply(context):
    from pathlib import Path
    context.patch_class('launcher', 8, 'Lcom/yaber/tvlauncher/MainActivity;', add_lifecycle_hooks)
    context.add_java('launcher', Path(__file__).parent / 'src')
