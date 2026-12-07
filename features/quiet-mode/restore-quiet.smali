# A volatile marker permits one restore per boot, across launcher restarts.
# Calls the same OEM setter as the existing launcher button and retains its
# existing high-temperature guard. No PWM, thermal policy or driver writes.
.method private k11RestoreQuietMode()V
    .locals 4
    :try_start
    const-string v0, "sys.k11.quiet.restore_done"
    const-string v1, "0"
    invoke-static {v0, v1}, Lcom/yaber/tvlauncher/utils/Utils;->getProperty(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    const-string v2, "1"
    invoke-virtual {v2, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-nez v0, :done
    iget-object v3, p0, Lcom/yaber/tvlauncher/MainActivity;->mSystemImpHelper:Lcom/yaber/tvlauncher/interfaces/ISystemImpHelper;
    if-eqz v3, :done
    const-string v0, "sys.k11.quiet.restore_done"
    invoke-static {v0, v2}, Lcom/yaber/tvlauncher/utils/Utils;->setProperty(Ljava/lang/String;Ljava/lang/String;)V
    const-string v0, "persist.sys.k11.quiet_mode"
    const-string v1, ""
    invoke-static {v0, v1}, Lcom/yaber/tvlauncher/utils/Utils;->getProperty(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;
    move-result-object v0
    invoke-virtual {v2, v0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z
    move-result v0
    if-eqz v0, :done
    invoke-static {}, Lcom/yaber/tvlauncher/utils/Utils;->isTemFiveLevel()Z
    move-result v0
    if-nez v0, :done
    invoke-interface {v3}, Lcom/yaber/tvlauncher/interfaces/ISystemImpHelper;->isSilentMode()Z
    move-result v0
    if-nez v0, :done
    const/4 v0, 0x1
    invoke-interface {v3, v0}, Lcom/yaber/tvlauncher/interfaces/ISystemImpHelper;->setSilentMode(I)V
    iget-object v1, p0, Lcom/yaber/tvlauncher/MainActivity;->mSilentImage:Landroid/widget/ImageView;
    if-eqz v1, :done
    const/4 v0, 0x0
    invoke-virtual {v1, v0}, Landroid/widget/ImageView;->setVisibility(I)V
    :try_end
    .catch Ljava/lang/RuntimeException; {:try_start .. :try_end} :failed
    :done
    return-void
    :failed
    move-exception v0
    const-string v1, "K11QuietMode"
    const-string v2, "Stock Quiet Mode restore failed; keeping native state"
    invoke-static {v1, v2, v0}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method
