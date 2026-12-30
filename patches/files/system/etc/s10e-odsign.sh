#!/system/bin/sh
# S10e port: stand-in for /system/bin/odsign.
# The real odsign fails on this device (keystore/early-boot key on the Android 12 Samsung vendor) and its
# error path wipes ART's on-device artifacts and sets odsign.verification.success=0, which makes zygote
# start with -Xdeny-art-apex-data-files. The prebuilt boot image and odex files are compiled for the
# userfaultfd GC, which the 4.14 kernel lacks (no CONFIG_USERFAULTFD), so without odrefresh's /data
# artifacts (compiled for the CC GC) the whole framework runs uncompiled.
# odrefresh --compile is a no-op when /data/misc/apexdata/com.android.art is up to date.
setprop odsign.key.done 1
/apex/com.android.art/bin/odrefresh --compile
rc=$?
log -t s10e-odsign "odrefresh --compile exit $rc (0 = up to date, 80 = compiled)"
if [ $rc = 0 ] || [ $rc = 80 ]; then
    setprop odsign.verification.success 1
else
    setprop odsign.verification.success 0
fi
setprop odsign.verification.done 1
setprop ctl.stop odsign
