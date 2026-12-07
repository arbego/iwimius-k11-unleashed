# Additional methods on PackageInstallerActivity. Normal file installs retain
# the original onClick body; sessions approve/reject the already staged APKs.
.method private k11CompleteSession(Z)V
    .locals 4
    iget v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    if-ltz v0, :done
    :try_start
    iget-object v1, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mInstaller:Landroid/content/pm/PackageInstaller;
    invoke-virtual {v1, v0, p1}, Landroid/content/pm/PackageInstaller;->setPermissionsResult(IZ)V
    :try_end
    .catch Ljava/lang/RuntimeException; {:try_start .. :try_end} :failed
    goto :clear
    :failed
    move-exception v1
    const-string v2, "K11Installer"
    const-string v3, "Installation session decision failed"
    invoke-static {v2, v3, v1}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    const-string v1, "Installation session expired. Please try installing again."
    const/4 v2, 0x1
    invoke-static {p0, v1, v2}, Landroid/widget/Toast;->makeText(Landroid/content/Context;Ljava/lang/CharSequence;I)Landroid/widget/Toast;
    move-result-object v1
    invoke-virtual {v1}, Landroid/widget/Toast;->show()V
    :clear
    const/4 v0, -0x1
    iput v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    :done
    invoke-virtual {p0}, Landroid/app/Activity;->finish()V
    return-void
.end method

.method public onBackPressed()V
    .locals 1
    iget v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    if-ltz v0, :ordinary_back
    const/4 v0, 0x0
    invoke-direct {p0, v0}, Lcom/android/packageinstaller/PackageInstallerActivity;->k11CompleteSession(Z)V
    return-void
    :ordinary_back
    invoke-super {p0}, Landroid/app/Activity;->onBackPressed()V
    return-void
.end method
