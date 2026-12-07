.method static final synthetic getPackageUri_aroundBody14(Lcom/android/packageinstaller/PackageInstallerActivity;Lorg/aspectj/lang/JoinPoint;)V
    .locals 6
    const/4 v0, -0x1
    iput v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    const/4 v0, 0x0
    iput-object v0, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mPackageURI:Landroid/net/Uri;
    invoke-virtual {p0}, Landroid/app/Activity;->getIntent()Landroid/content/Intent;
    move-result-object v0
    const-string v1, "from"
    invoke-virtual {v0, v1}, Landroid/content/Intent;->getStringExtra(Ljava/lang/String;)Ljava/lang/String;
    move-result-object v1
    if-eqz v1, :source_done
    iput-object v1, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->source:Ljava/lang/String;
    :source_done
    invoke-virtual {p0}, Landroid/app/Activity;->getPackageManager()Landroid/content/pm/PackageManager;
    move-result-object v1
    iput-object v1, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mPm:Landroid/content/pm/PackageManager;
    invoke-virtual {v1}, Landroid/content/pm/PackageManager;->getPackageInstaller()Landroid/content/pm/PackageInstaller;
    move-result-object v1
    iput-object v1, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mInstaller:Landroid/content/pm/PackageInstaller;
    const-string v2, "android.content.pm.action.CONFIRM_PERMISSIONS"
    invoke-virtual {v0}, Landroid/content/Intent;->getAction()Ljava/lang/String;
    move-result-object v3
    invoke-virtual {v2, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v2
    if-eqz v2, :ordinary
    const-string v2, "android.content.pm.extra.SESSION_ID"
    const/4 v3, -0x1
    invoke-virtual {v0, v2, v3}, Landroid/content/Intent;->getIntExtra(Ljava/lang/String;I)I
    move-result v2
    if-ltz v2, :invalid
    invoke-virtual {v1, v2}, Landroid/content/pm/PackageInstaller;->getSessionInfo(I)Landroid/content/pm/PackageInstaller$SessionInfo;
    move-result-object v3
    if-eqz v3, :invalid
    new-instance v4, Lcom/android/packageinstaller/SessionInfoCompat;
    invoke-direct {v4, v3}, Lcom/android/packageinstaller/SessionInfoCompat;-><init>(Landroid/content/pm/PackageInstaller$SessionInfo;)V
    iget-boolean v3, v4, Lcom/android/packageinstaller/SessionInfoCompat;->sealed:Z
    if-eqz v3, :invalid
    iget-object v3, v4, Lcom/android/packageinstaller/SessionInfoCompat;->resolvedBaseCodePath:Ljava/lang/String;
    if-eqz v3, :invalid
    new-instance v4, Ljava/io/File;
    invoke-direct {v4, v3}, Ljava/io/File;-><init>(Ljava/lang/String;)V
    invoke-virtual {v4}, Ljava/io/File;->isFile()Z
    move-result v5
    if-eqz v5, :invalid
    invoke-static {v4}, Landroid/net/Uri;->fromFile(Ljava/io/File;)Landroid/net/Uri;
    move-result-object v3
    iput-object v3, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mPackageURI:Landroid/net/Uri;
    iput v2, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mK11SessionId:I
    return-void
    :ordinary
    invoke-virtual {v0}, Landroid/content/Intent;->getData()Landroid/net/Uri;
    move-result-object v1
    if-eqz v1, :invalid
    iput-object v1, p0, Lcom/android/packageinstaller/PackageInstallerActivity;->mPackageURI:Landroid/net/Uri;
    return-void
    :invalid
    const-string v0, "K11Installer"
    const-string v1, "Missing, unsealed or unreadable installation session/URI"
    invoke-static {v0, v1}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;)I
    const/4 v0, 0x0
    invoke-virtual {p0, v0}, Landroid/app/Activity;->setResult(I)V
    invoke-virtual {p0}, Landroid/app/Activity;->finish()V
    return-void
.end method
