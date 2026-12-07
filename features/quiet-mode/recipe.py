from pathlib import Path
from k11tools.build import load_module


def apply(context):
    patch = load_module(Path(__file__).parent / 'patch.py')
    for package, index, descriptor in [
        ('launcher', 7, 'Lcom/yaber/tvlauncher/utils/Utils;'),
        ('settings', 6, 'Lcom/yaber/tvsettings/utils/Utils;')
    ]:
        context.patch_class(package, index, descriptor,
                            lambda source, cls=descriptor: patch.property_writer(source, cls))
    context.patch_class('launcher', 8, 'Lcom/yaber/tvlauncher/MainActivity;', patch.launcher_main)
