from pathlib import Path
import re
from k11tools.common import K11Error


def edit_method(source, signature, marker, hook):
    matches = [m for m in re.finditer(r'^\.method[^\n]*\n.*?^\.end method', source, re.M | re.S)
               if signature in m.group().splitlines()[0]]
    if len(matches) != 1 or matches[0].group().count(marker) != 1:
        raise K11Error('The stock Game Mode menu patch point does not match.')
    match = matches[0]
    changed = match.group().replace(marker, hook, 1)
    return source[:match.start()] + changed + source[match.end():]


def append_hook(source):
    marker = '    :cond_569\n'
    hook = marker + ('\n    invoke-static/range {p0 .. p1}, '
                     'Llocal/k11/settings/GameModeMenu;->append(Ljava/lang/Object;I)V\n')
    return edit_method(source, 'showSettingDetailList(I)V', marker, hook)


def bind_hook(source):
    marker = '    return-void\n'
    hook = ('    invoke-static/range {p1 .. p2}, '
            'Llocal/k11/settings/GameModeMenu;->bind(Ljava/lang/Object;Ljava/lang/Object;)V\n\n' + marker)
    signature = 'onBindViewHolder(Landroidx/leanback/widget/Presenter$ViewHolder;Ljava/lang/Object;)V'
    return edit_method(source, signature, marker, hook)


def apply(context):
    context.patch_class('settings', 6, 'Lcom/yaber/tvsettings/FloatWindowService;', append_hook)
    context.patch_class('settings', 8, 'Lcom/yaber/tvsettings/adapter/ProjectionModePresenter;', bind_hook)
    context.add_java('settings', Path(__file__).parent / 'src')
