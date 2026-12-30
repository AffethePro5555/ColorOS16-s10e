#!/system/bin/sh
# S10e port: this image has no setup wizard, so nothing ever marks the device as set up. Without these two
# flags ColorOS hides the navigation buttons and the launcher refuses home/recents gestures.
[ "$(settings get global device_provisioned)" = 1 ] || settings put global device_provisioned 1
[ "$(settings get secure user_setup_complete)" = 1 ] || settings put secure user_setup_complete 1

# S10e port (patched12): compile the main apps once per install. The shipped odex files are built for the
# userfaultfd GC, which the 4.14 kernel lacks, so ART ignores their code and these apps run uncompiled.
# Android's own first-boot dexopt only asks for "verify" and skips them, hence -f.
# Runs in the background for a few minutes; already running apps use the new code after a reboot.
# Progress: adb logcat -s s10e-dexopt      Run again: adb shell setprop persist.s10e.dexopt 0, reboot
V=12
[ "$(getprop persist.s10e.dexopt)" = $V ] && exit 0
sleep 30
ok=0
for p in com.android.systemui com.android.launcher com.android.settings com.oplus.gesture \
         com.android.contacts com.android.incallui com.android.mms com.coloros.filemanager \
         com.coloros.alarmclock; do
    r="$(cmd package compile -m speed -f $p 2>&1)"
    case "$r" in *Success*) ok=$((ok + 1)) ;; esac
    log -t s10e-dexopt "$p: $r"
done
# Not marked as done if nothing compiled, or if the phone was switched off halfway: next boot tries again.
[ $ok -gt 0 ] && setprop persist.s10e.dexopt $V
log -t s10e-dexopt "finished, $ok compiled"
