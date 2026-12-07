from pathlib import Path
import re
from k11tools.common import K11Error

BASE = Path(__file__).resolve().parent
ACTIVITY = 'Lcom/android/packageinstaller/PackageInstallerActivity;'
COMPAT = 'Lcom/android/packageinstaller/SessionInfoCompat;'


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise K11Error('The installer patch anchor does not match.')
    return text.replace(old, new, 1)


def patch_activity(original):
    code = replace_once(original, '# instance fields',
        '# instance fields\n.field private mK11SessionId:I\n')
    anchor = '    invoke-direct {p0}, Landroid/app/Activity;-><init>()V'
    code = replace_once(code, anchor, anchor + '\n\n    const/4 v0, -0x1\n'
        '    iput v0, p0, '+ACTIVITY+'->mK11SessionId:I')
    pattern = r'(?m)^\.method static final synthetic getPackageUri_aroundBody14\([^\n]+\n.*?^\.end method'
    code, count = re.subn(pattern, lambda m: (BASE/'session-reader.smali').read_text().strip(), code, flags=re.S)
    if count != 1:
        raise K11Error('Session reader not uniquely replaced')
    # Existing registers v0/v1 are available at entry; p0/p1/p2 remain unchanged
    # when the ordinary APK branch is entered.
    prefix = '''    iget v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    if-ltz v0, :k11_ordinary_click
    iget-object v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mOk:Landroid/widget/Button;
    if-ne p1, v0, :k11_cancel_click
    invoke-virtual {v0}, Landroid/widget/Button;->isEnabled()Z
    move-result v0
    if-eqz v0, :k11_click_done
    const/4 v0, 0x1
    invoke-direct {p0, v0}, Lcom/android/packageinstaller/PackageInstallerActivity;->k11CompleteSession(Z)V
    return-void
    :k11_cancel_click
    iget-object v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mCancel:Landroid/widget/Button;
    if-ne p1, v0, :k11_click_done
    const/4 v0, 0x0
    invoke-virtual {p0, v0}, Landroid/app/Activity;->setResult(I)V
    invoke-direct {p0, v0}, Lcom/android/packageinstaller/PackageInstallerActivity;->k11CompleteSession(Z)V
    :k11_click_done
    return-void
    :k11_ordinary_click
'''
    click_pattern = r'(?m)^\.method static final synthetic onClick_aroundBody20\([^\n]+\n.*?^\.end method'
    def patch_click(match):
        return replace_once(match.group(), '    .line 539\n', prefix + '\n    .line 539\n')
    code, count = re.subn(click_pattern, patch_click, code, flags=re.S)
    if count != 1:
        raise K11Error('Confirmation click handler not unique')
    anchor = '    invoke-direct {p0}, '+ACTIVITY+'->getPackageUri()V'
    code = replace_once(code, anchor, anchor + '''

    invoke-virtual {p0}, Landroid/app/Activity;->isFinishing()Z
    move-result v0
    if-eqz v0, :k11_valid_request
    invoke-virtual {p2}, Lcom/konka/android/kkui/lib/KKProgressDialog;->dismiss()V
    return-void
    :k11_valid_request
''')
    if '.method public onBackPressed()V' in code or 'k11CompleteSession(Z)V\n' in original:
        raise K11Error('Unexpected pre-existing session actions')
    code += '\n' + (BASE/'session-actions.smali').read_text()
    return code


def apply(context):
    context.patch_class('installer', 1, ACTIVITY, patch_activity)
    replacement = (BASE / 'SessionInfoCompat.smali').read_text(encoding='utf-8')
    context.patch_class('installer', 1, COMPAT, lambda original: replacement)
