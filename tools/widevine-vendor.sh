#!/system/bin/sh
# Add or remove one known plugin. Preserve every other vendor file.
set -eu

action=${1:?install or rollback required}
source_file=${2:-}
plugin=/vendor/lib/mediadrm/libwvdrmengine.so
clear=/vendor/lib/mediadrm/libdrmclearkeyplugin.so
hal=/vendor/lib/hw/android.hardware.drm@1.0-impl.so
expected=77f9a0218aac547cbf6d88b19508671d97aa5e36ab7cf15c881026c13489073a
clear_expected=de3954eaa97abbddfc137715a05c7fc6b48c99a0f9c5f6e023b1463c34cb3c63
hal_expected=c57a4aaeed4e42a3696aa7619c8c1a382d21b8371938812324dafa410426ac37
vendor_writable=0
temporary_file=

digest() { sha256sum "$1" | awk '{print $1}'; }
fail() { echo "$*" >&2; exit 1; }
cleanup() {
    result=$?
    trap - EXIT
    if [ -n "$temporary_file" ]; then rm -f "$temporary_file"; fi
    if [ "$vendor_writable" = 1 ]; then
        sync
        mount -o remount,ro /vendor || { echo 'Could not restore vendor read-only' >&2; exit 2; }
    fi
    exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

# Refuse temporary overlays, symlinks, another partition, and writable mounts.
mount_count=$(awk '$2 == "/vendor" { n++ } END { print n+0 }' /proc/mounts)
[ "$mount_count" = 1 ] || fail 'Expected one vendor mount'
mount_info=$(awk '$2 == "/vendor" { print $1, $3, $4 }' /proc/mounts)
set -- $mount_info
[ "$(readlink -f "$1")" = /dev/block/mmcblk0p24 ] || fail 'Different vendor partition'
[ "$2" = ext4 ] || fail 'Vendor is not ext4'
case ,$3, in *,ro,*) ;; *) fail 'Vendor is not read-only' ;; esac
if awk '$2 ~ /^\/vendor\// { found=1 } END { exit !found }' /proc/mounts; then
    fail 'Temporary vendor mount is present'
fi
[ "$(blockdev --getsize64 /dev/block/mmcblk0p24)" = 104857600 ] || fail 'Vendor size differs'
[ ! -L "$plugin" ] || fail 'Destination is a symlink'
[ "$(digest "$clear")" = "$clear_expected" ] || fail 'Factory ClearKey differs'
[ "$(digest "$hal")" = "$hal_expected" ] || fail 'Factory DRM HAL differs'

case "$action" in
    install)
        [ ! -e "$plugin" ] || fail 'Widevine already exists'
        [ -f "$source_file" ] || fail 'Staged candidate missing'
        [ "$(digest "$source_file")" = "$expected" ] || fail 'Candidate hash differs'
        ;;
    rollback)
        [ -f "$plugin" ] || fail 'No installed Widevine plugin'
        [ "$(digest "$plugin")" = "$expected" ] || fail 'Installed Widevine differs'
        ;;
    *) fail 'Unknown action' ;;
esac
label=$(ls -Zd "$clear" | awk '{for(i=1;i<=NF;i++) if($i ~ /^u:object_r:/) print $i}')
case "$label" in u:object_r:*:s0) ;; *) fail 'Cannot read the factory SELinux label' ;; esac

vendor_writable=1
mount -o remount,rw /vendor
if [ "$action" = install ]; then
    temporary_file=/vendor/lib/mediadrm/.k11-widevine-new.$$
    cp "$source_file" "$temporary_file"
    chown 0:0 "$temporary_file"
    chmod 644 "$temporary_file"
    chcon "$label" "$temporary_file"
    [ "$(digest "$temporary_file")" = "$expected" ] || fail 'Copied library hash differs'
    mv "$temporary_file" "$plugin"
    temporary_file=
else
    rm "$plugin"
fi
sync
mount -o remount,ro /vendor
vendor_writable=0
[ "$(digest "$clear")" = "$clear_expected" ] || fail 'ClearKey changed'
[ "$(digest "$hal")" = "$hal_expected" ] || fail 'DRM HAL changed'
setprop ctl.restart mediadrm
echo "$action complete; vendor returned to read-only"
