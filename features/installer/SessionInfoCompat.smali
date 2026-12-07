.class public Lcom/android/packageinstaller/SessionInfoCompat;
.super Ljava/lang/Object;
.source "SessionInfoCompat.java"

.field public resolvedBaseCodePath:Ljava/lang/String;
.field public sealed:Z
.field private sessionInfo:Landroid/content/pm/PackageInstaller$SessionInfo;

.method public constructor <init>(Landroid/content/pm/PackageInstaller$SessionInfo;)V
    .locals 3
    invoke-direct {p0}, Ljava/lang/Object;-><init>()V
    iput-object p1, p0, Lcom/android/packageinstaller/SessionInfoCompat;->sessionInfo:Landroid/content/pm/PackageInstaller$SessionInfo;
    :try_start
    invoke-virtual {p1}, Ljava/lang/Object;->getClass()Ljava/lang/Class;
    move-result-object v0
    const-string v1, "resolvedBaseCodePath"
    invoke-virtual {v0, v1}, Ljava/lang/Class;->getDeclaredField(Ljava/lang/String;)Ljava/lang/reflect/Field;
    move-result-object v1
    const/4 v2, 0x1
    invoke-virtual {v1, v2}, Ljava/lang/reflect/Field;->setAccessible(Z)V
    invoke-virtual {v1, p1}, Ljava/lang/reflect/Field;->get(Ljava/lang/Object;)Ljava/lang/Object;
    move-result-object v1
    check-cast v1, Ljava/lang/String;
    iput-object v1, p0, Lcom/android/packageinstaller/SessionInfoCompat;->resolvedBaseCodePath:Ljava/lang/String;
    const-string v1, "sealed"
    invoke-virtual {v0, v1}, Ljava/lang/Class;->getDeclaredField(Ljava/lang/String;)Ljava/lang/reflect/Field;
    move-result-object v1
    invoke-virtual {v1, v2}, Ljava/lang/reflect/Field;->setAccessible(Z)V
    invoke-virtual {v1, p1}, Ljava/lang/reflect/Field;->getBoolean(Ljava/lang/Object;)Z
    move-result v1
    iput-boolean v1, p0, Lcom/android/packageinstaller/SessionInfoCompat;->sealed:Z
    :try_end
    .catch Ljava/lang/Exception; {:try_start .. :try_end} :failed
    return-void
    :failed
    move-exception v0
    const/4 v1, 0x0
    iput-object v1, p0, Lcom/android/packageinstaller/SessionInfoCompat;->resolvedBaseCodePath:Ljava/lang/String;
    iput-boolean v1, p0, Lcom/android/packageinstaller/SessionInfoCompat;->sealed:Z
    const-string v1, "K11Installer"
    const-string v2, "Cannot read installation session"
    invoke-static {v1, v2, v0}, Landroid/util/Log;->w(Ljava/lang/String;Ljava/lang/String;Ljava/lang/Throwable;)I
    return-void
.end method
